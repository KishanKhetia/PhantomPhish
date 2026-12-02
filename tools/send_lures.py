#!/usr/bin/env python3
"""Optional mail-merge sender for PhantomPhish lure emails.

PhantomPhish's core deliberately does not send email; this is an *opt-in* helper
for operators who need to deliver personalized lures from their own authorized
mail infrastructure. It is built to stay a simulation tool, not a spam cannon:

  * SMTP credentials come ONLY from environment variables - never a file, never
    a CLI flag, never stored.
  * DRY-RUN by default. Nothing is sent unless you pass --send AND the
    authorization gate passes.
  * Honors the same authorization gate as the server (require_authorization).
  * Pulls each recipient's unique link + open-pixel from the campaign, so
    {{firstname}}/{{lastname}}/{{name}}/{{email}}/{{link}}/{{pixel}} are filled
    automatically per person.
  * --limit lets you cap a run (e.g. send to just yourself first).

Required env vars for an actual send:
    SMTP_HOST, SMTP_USER, SMTP_PASS, MAIL_FROM        (SMTP_PORT optional, default 587)

Examples:
    # Dry run - prints what WOULD be sent, sends nothing:
    python tools/send_lures.py --campaign c_XXXX --template lure_emails/html/office365_password_expiry.html

    # Send for real (after exporting SMTP_* and authorizing), just the first recipient:
    export PHANTOMPHISH_AUTHORIZED=1
    export SMTP_HOST=smtp.gmail.com SMTP_USER=you@gmail.com SMTP_PASS=app_password MAIL_FROM=you@gmail.com
    python tools/send_lures.py --campaign c_XXXX \
        --template lure_emails/html/office365_password_expiry.html \
        --base-url https://login.yourdomain.com --limit 1 --send
"""

import argparse
import os
import re
import smtplib
import ssl
import sys
from email.message import EmailMessage
from pathlib import Path

# Make the project root importable when run as `python tools/send_lures.py`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.engine import PhantomEngine  # noqa: E402
from core.security import AuthorizationError  # noqa: E402

REQUIRED_ENV = ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "MAIL_FROM")


def load_engine():
    # Reuse the engine so config is merged with config.local.yaml (the real
    # encryption key) exactly as the rest of the tool loads it. Loading config
    # any other way would use the wrong key and fail to decrypt stored data.
    engine = PhantomEngine()
    return engine.config, engine.security, engine.campaigns


def split_name(full):
    parts = (full or "").split()
    first = parts[0] if parts else ""
    last = " ".join(parts[1:]) if len(parts) > 1 else ""
    return first, last


def extract_subject(template_text, template_path):
    # HTML: "<!-- Subject: ... -->"   Markdown: "Subject: ..." on line 1
    m = re.search(r"<!--\s*Subject:\s*(.*?)\s*-->", template_text)
    if m:
        return m.group(1)
    first = template_text.splitlines()[0]
    if first.lower().startswith("subject:"):
        return first.split(":", 1)[1].strip()
    return "(no subject)"


def fill(template_text, *, first, last, name, email, link, pixel):
    subs = {
        "{{firstname}}": first or "there",
        "{{lastname}}": last,
        "{{name}}": name or "there",
        "{{email}}": email,
        "{{link}}": link,
        "{{pixel}}": pixel,
    }
    out = template_text
    for k, v in subs.items():
        out = out.replace(k, v)
    return out


def build_message(sender, to_addr, subject, body, is_html):
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to_addr
    msg["Subject"] = subject
    if is_html:
        msg.set_content("This message requires an HTML-capable email client.")
        msg.add_alternative(body, subtype="html")
    else:
        msg.set_content(body)
    return msg


def main():
    ap = argparse.ArgumentParser(description="PhantomPhish opt-in lure mailer (dry-run by default)")
    ap.add_argument("--campaign", required=True, help="Campaign id (e.g. c_XXXX)")
    ap.add_argument("--template", required=True, help="Path to a lure email (lure_emails/... .html or .md)")
    ap.add_argument("--base-url", default=None, help="Landing base URL; defaults to the campaign's landing_domain")
    ap.add_argument("--limit", type=int, default=None, help="Only process the first N recipients (test safely)")
    ap.add_argument("--send", action="store_true", help="Actually send. Without this, dry-run only.")
    ap.add_argument("--allow-localhost", action="store_true",
                    help="Permit --send against a loopback base (deliberate same-machine test only).")
    ap.add_argument("--i-am-authorized", action="store_true",
                    help="Override the authorized-domains scope check (logged).")
    args = ap.parse_args()

    template_path = Path(args.template)
    if not template_path.exists():
        print(f"[!] Template not found: {template_path}")
        sys.exit(1)
    template_text = template_path.read_text(encoding="utf-8")
    is_html = template_path.suffix.lower() == ".html"
    subject = extract_subject(template_text, template_path)

    config, security, campaigns = load_engine()
    campaign = campaigns.get_campaign(args.campaign)
    if not campaign:
        print(f"[!] Campaign {args.campaign} not found. Use: python phantom.py campaign list")
        sys.exit(1)

    base = args.base_url or campaign.get("landing_domain") or "localhost:8080"
    if not base.startswith("http"):
        base = "http://" + base
    base = base.rstrip("/")

    # A loopback base means every link points at the RECIPIENT's own machine
    # and opens a blank page. Never let that get delivered by accident.
    base_host = base.split("://", 1)[-1].split("/")[0].split(":")[0].lower()
    is_loopback = base_host in {"localhost", "127.0.0.1", "0.0.0.0", "::1", ""}
    if is_loopback:
        print(
            f"\n[!] Link base is '{base}' (localhost/loopback). Links built against\n"
            "    it point at each recipient's OWN machine and open a blank page.\n"
            "    Pass the public URL recipients can reach, e.g.:\n"
            "      --base-url https://your-tunnel.trycloudflare.com\n"
        )
        if args.send and not args.allow_localhost:
            print("[!] Refusing to --send dead localhost links. "
                  "Use --allow-localhost only for a deliberate same-machine test.\n")
            sys.exit(1)

    recipients = campaigns.list_recipients(args.campaign)
    if args.limit is not None:
        recipients = recipients[: args.limit]
    if not recipients:
        print("[!] No recipients on this campaign. Add some with 'campaign add-recipients'.")
        sys.exit(1)

    # Hard gate + scope + credential check ONLY when actually sending.
    if args.send:
        try:
            security.require_authorization()
        except AuthorizationError as e:
            print(f"\n[!] {e}\n")
            sys.exit(2)

        host = base.split("://", 1)[-1].split("/")[0].split(":")[0].lower()
        ok, reason = security.check_domain_authorization(host)
        if not ok:
            if not args.i_am_authorized:
                print(
                    f"\n[!] Refusing to send: {reason}.\n"
                    f"    '{host}' is not an authorized landing domain. Add it to\n"
                    "    config/authorized_domains.json with an 'expires' timestamp\n"
                    '    (or a wildcard like "*.trycloudflare.com" for a lab tunnel),\n'
                    "    or pass --i-am-authorized to override this once (logged).\n"
                )
                sys.exit(1)
            print(f"\n[!] SCOPE OVERRIDE ({reason}) - sending anyway because "
                  "--i-am-authorized was passed.\n")
            security.logger.warning(
                "Scope override used when sending to landing host '%s': %s", host, reason)
        missing = [v for v in REQUIRED_ENV if not os.environ.get(v)]
        if missing:
            print(f"[!] Missing SMTP env vars: {', '.join(missing)}")
            print("    Set them in your shell (never commit credentials).")
            sys.exit(1)

    mode = "SEND" if args.send else "DRY-RUN"
    print(f"\n== PhantomPhish lure mailer [{mode}] ==")
    print(f"   campaign : {campaign['name']} ({args.campaign})")
    print(f"   template : {template_path}  (subject: {subject!r})")
    print(f"   base URL : {base}")
    print(f"   targets  : {len(recipients)}\n")

    if not args.send:
        for rec in recipients:
            link = campaigns.generate_link(base, args.campaign, rec["rid"])
            print(f"   [would send] {rec.get('email')}  ->  {link}")
        print("\n   Dry run only. Re-run with --send (and SMTP_* env vars) to deliver.")
        return

    sender = os.environ["MAIL_FROM"]
    host = os.environ["SMTP_HOST"]
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASS"]

    sent = 0
    with smtplib.SMTP(host, port) as server:
        server.starttls(context=ssl.create_default_context())
        server.login(user, password)
        for rec in recipients:
            email = rec.get("email") or ""
            first, last = split_name(rec.get("name"))
            link = campaigns.generate_link(base, args.campaign, rec["rid"])
            pixel = f"{base}/px.gif?c={args.campaign}&r={rec['rid']}"
            body = fill(
                template_text, first=first, last=last, name=rec.get("name") or "",
                email=email, link=link, pixel=pixel,
            )
            msg = build_message(sender, email, subject, body, is_html)
            server.send_message(msg)
            sent += 1
            print(f"   sent -> {email}")
    print(f"\n   Done. {sent} message(s) sent.")


if __name__ == "__main__":
    main()
