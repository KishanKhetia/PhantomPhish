#!/usr/bin/env python3
"""PhantomPhish - authorized phishing-simulation framework.

A tool for running and measuring internal security-awareness phishing
exercises. It is intended solely for simulations you are authorized to run
against your own organization or a client under a signed engagement.
"""

import argparse
import sys
from pathlib import Path

from core.engine import PhantomEngine
from core.security import AuthorizationError

DEFAULT_RECIPIENTS_FILE = "recipients.sample.txt"


def _base_host(base):
    """Extract just the hostname from a base URL or host:port string."""
    b = (base or "").strip()
    if "://" in b:
        b = b.split("://", 1)[1]
    return b.split("/")[0].split(":")[0].lower()


def _enforce_scope(engine, base, override):
    """Block work against a landing domain that isn't authorized (or has
    expired), unless the operator explicitly overrides. Loopback is exempt."""
    host = _base_host(base)
    ok, reason = engine.security.check_domain_authorization(host)
    if ok:
        return
    if override:
        print(f"\n  !! SCOPE OVERRIDE ({reason}) - proceeding because "
              "--i-am-authorized was passed.\n")
        engine.security.logger.warning(
            "Scope override used for landing host '%s': %s", host, reason)
        return
    print(
        f"\n[!] Refusing: {reason}.\n"
        f"    '{host}' is not an authorized landing domain for this engagement.\n"
        "    Add it to config/authorized_domains.json with an 'expires' timestamp:\n"
        f'      "{host}": {{"authorized_by": "...", "expires": <unix_ts>,\n'
        '                   "purpose": "...", "contact": "..."}\n'
        '    (or a wildcard like "*.trycloudflare.com" for an ephemeral lab tunnel),\n'
        "    or pass --i-am-authorized to override this once (the override is logged).\n"
    )
    sys.exit(1)


def _is_loopback_base(base):
    """True if a link base points at the local machine. Such a link is dead
    the moment it lands in a recipient's inbox (it resolves to *their* machine),
    so we warn before generating email links against it."""
    b = (base or "").lower()
    for sep in ("://",):
        if sep in b:
            b = b.split(sep, 1)[1]
    host = b.split("/")[0].split(":")[0]
    return host in {"localhost", "127.0.0.1", "0.0.0.0", "::1", ""}


def _warn_if_loopback(base):
    if _is_loopback_base(base):
        print(
            "\n  !! WARNING: link base is '"
            + str(base)
            + "' (localhost/loopback).\n"
            "     Links built against it point at the RECIPIENT's own machine and\n"
            "     will open a blank page in their inbox. For a real test, pass the\n"
            "     public URL recipients can reach, e.g.:\n"
            "       --base-url https://your-tunnel.trycloudflare.com\n"
        )
        return True
    return False


def _parse_recipient_file(path):
    """Parse a recipients file. One recipient per line, in any of these forms:

        email
        email,Full Name
        email,First,Last        <- first + last name in separate columns

    Returns (email, name) tuples with name assembled as "First Last".
    """
    recipients = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(",")]
            email = parts[0]
            if len(parts) >= 3:
                name = f"{parts[1]} {parts[2]}".strip()
            elif len(parts) == 2:
                name = parts[1]
            else:
                name = ""
            recipients.append((email, name))
    return recipients

BANNER = r"""
  ___  _                 _              ___  _    _      _
 | _ \| |_  __ _ _ _  __| |_ ___ _ __ | _ \| |_ (_)___ | |_
 |  _/| ' \/ _` | ' \/ _|  _/ _ \ '  \|  _/| ' \| (_-< | ' \
 |_|  |_||_\__,_|_||_\__|\__\___/_|_|_|_|  |_||_|_/__/ |_||_|
        authorized security-awareness simulations only
"""


def cmd_list_templates(engine, args):
    grouped = engine.templates.get_templates_by_category()
    print("Available templates:")
    for category, names in grouped.items():
        if names:
            print(f"\n  {category}:")
            for n in names:
                print(f"    - {category}/{n}")


def cmd_serve(engine, args):
    try:
        engine.start_server(port=args.port, host=args.host)
    except AuthorizationError as e:
        print(f"\n[!] {e}\n")
        sys.exit(2)


def cmd_dashboard(engine, args):
    from core.admin import run_dashboard
    run_dashboard(engine.config, port=args.port)


def cmd_campaign_create(engine, args):
    if not engine.templates.template_exists(args.template):
        print(f"Error: template '{args.template}' not found. Use 'list-templates'.")
        sys.exit(1)
    cid = engine.campaigns.create_campaign(args.name, args.template, args.landing_domain)
    print(f"Created campaign: {cid}")
    print(f"  name     : {args.name}")
    print(f"  template : {args.template}")
    print("Next: add recipients with 'campaign add-recipients --campaign %s ...'" % cid)


def cmd_campaign_list(engine, args):
    campaigns = engine.campaigns.list_campaigns()
    if not campaigns:
        print("No campaigns yet.")
        return
    print(f"{'ID':<14} {'Status':<9} {'Template':<26} Name")
    print("-" * 70)
    for c in campaigns:
        print(f"{c['id']:<14} {c['status']:<9} {c['template']:<26} {c['name']}")


def cmd_campaign_add_recipients(engine, args):
    recipients = []
    if args.file:
        recipients += _parse_recipient_file(args.file)
    if args.emails:
        recipients += [(e.strip(), "") for e in args.emails.split(",") if e.strip()]
    if not recipients:
        print("No recipients supplied. Use --emails a@b.com,c@d.com or --file list.txt")
        sys.exit(1)
    created = engine.campaigns.add_recipients_bulk(args.campaign, recipients)
    print(f"Added {len(created)} recipient(s) to {args.campaign}.")


def cmd_campaign_quickstart(engine, args):
    """One-shot: create a campaign, add recipients, print links + next steps."""
    template = args.template
    if not engine.templates.template_exists(template):
        print(f"Error: template '{template}' not found. Use 'list-templates'.")
        sys.exit(1)

    recipients = []
    if args.emails:
        recipients += [(e.strip(), "") for e in args.emails.split(",") if e.strip()]
    file = args.file
    if not file and not args.emails and Path(DEFAULT_RECIPIENTS_FILE).exists():
        file = DEFAULT_RECIPIENTS_FILE
        print(f"No --emails/--file given; using {DEFAULT_RECIPIENTS_FILE}")
    if file:
        recipients += _parse_recipient_file(file)
    if not recipients:
        print(f"No recipients found. Pass --emails, --file, or create {DEFAULT_RECIPIENTS_FILE}")
        sys.exit(1)

    base = args.base_url
    _enforce_scope(engine, base, getattr(args, "i_am_authorized", False))
    _warn_if_loopback(base)
    cid = engine.campaigns.create_campaign(args.name, template, base)
    engine.campaigns.add_recipients_bulk(cid, recipients)

    print(f"\nCampaign ready: {cid}  ({args.name}, template {template})")
    print(f"Recipients: {len(recipients)}\n")
    print("Per-recipient lure links (put each in that person's email):")
    for rec in engine.campaigns.list_recipients(cid):
        link = engine.campaigns.generate_link(base, cid, rec["rid"])
        label = rec.get("name") or rec.get("email") or rec["rid"]
        print(f"  {label}: {link}")

    port = base.split(":")[-1] if ":" in base else "8080"
    print("\nNext steps:")
    print(f"  1. Start the server : python phantom.py serve --port {port}")
    print("  2. Recipients open their links above")
    print(f"  3. View results     : python phantom.py report --campaign {cid}")
    print(f"     Client CSV        : python phantom.py report --campaign {cid} --csv --out results.csv")


def cmd_campaign_links(engine, args):
    campaign = engine.campaigns.get_campaign(args.campaign)
    if not campaign:
        print(f"Campaign {args.campaign} not found.")
        sys.exit(1)
    base = args.base_url or campaign.get("landing_domain") or "localhost:8080"
    recipients = engine.campaigns.list_recipients(args.campaign)
    if not recipients:
        print("No recipients. Add some first with 'campaign add-recipients'.")
        return
    _enforce_scope(engine, base, getattr(args, "i_am_authorized", False))
    _warn_if_loopback(base)
    print(f"Per-recipient lure links for {args.campaign} ({campaign['name']}):\n")
    for rec in recipients:
        link = engine.campaigns.generate_link(base, args.campaign, rec["rid"])
        print(f"  {rec.get('email') or rec['rid']}")
        print(f"    {link}\n")


def cmd_report(engine, args):
    if args.json:
        output = engine.reports.render_json(args.campaign)
    elif args.csv:
        output = engine.reports.render_csv(args.campaign)
    else:
        output = engine.reports.render_text(args.campaign)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            f.write(output)
        print(f"Report written to {args.out}")
    else:
        print(output)


def build_parser():
    p = argparse.ArgumentParser(
        prog="phantom.py",
        description="PhantomPhish - authorized phishing-simulation framework",
    )
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("list-templates", help="List available lure templates")

    s = sub.add_parser("serve", help="Start the simulation delivery server")
    s.add_argument("--port", type=int, default=None)
    s.add_argument("--host", default=None, help="Bind host (default 127.0.0.1)")

    d = sub.add_parser("dashboard", help="Start the read-only reporting dashboard")
    d.add_argument("--port", type=int, default=5000)

    c = sub.add_parser("campaign", help="Manage campaigns")
    csub = c.add_subparsers(dest="subcommand", required=True)

    cc = csub.add_parser("create", help="Create a campaign")
    cc.add_argument("--name", required=True)
    cc.add_argument("--template", required=True, help="e.g. email/Gmail")
    cc.add_argument("--landing-domain", default="localhost:8080")

    csub.add_parser("list", help="List campaigns")

    ca = csub.add_parser("add-recipients", help="Add recipients to a campaign")
    ca.add_argument("--campaign", required=True)
    ca.add_argument("--emails", help="Comma-separated email addresses")
    ca.add_argument("--file", help="File with one email per line")

    cl = csub.add_parser("links", help="Generate per-recipient lure links")
    cl.add_argument("--campaign", required=True)
    cl.add_argument("--base-url", default=None)
    cl.add_argument("--i-am-authorized", action="store_true",
                    help="Override the authorized-domains scope check (logged).")

    qs = csub.add_parser(
        "quickstart",
        help="One-shot: create campaign, add recipients, print links + next steps",
    )
    qs.add_argument("--name", default="Demo Simulation")
    qs.add_argument("--template", default="email/Gmail", help="e.g. email/Gmail")
    qs.add_argument("--emails", help="Comma-separated emails (optional)")
    qs.add_argument("--file", help=f"Recipients file (optional; defaults to {DEFAULT_RECIPIENTS_FILE})")
    qs.add_argument("--base-url", default="localhost:8080")
    qs.add_argument("--i-am-authorized", action="store_true",
                    help="Override the authorized-domains scope check (logged).")

    r = sub.add_parser("report", help="Show a campaign report")
    r.add_argument("--campaign", required=True)
    r.add_argument("--json", action="store_true", help="Machine-readable JSON")
    r.add_argument("--csv", action="store_true", help="Client-deliverable CSV (one row per recipient)")
    r.add_argument("--out", help="Write the report to a file instead of stdout")

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()

    print(BANNER)
    engine = PhantomEngine()

    if args.command == "list-templates":
        cmd_list_templates(engine, args)
    elif args.command == "serve":
        cmd_serve(engine, args)
    elif args.command == "dashboard":
        cmd_dashboard(engine, args)
    elif args.command == "report":
        cmd_report(engine, args)
    elif args.command == "campaign":
        {
            "create": cmd_campaign_create,
            "list": cmd_campaign_list,
            "add-recipients": cmd_campaign_add_recipients,
            "links": cmd_campaign_links,
            "quickstart": cmd_campaign_quickstart,
        }[args.subcommand](engine, args)


if __name__ == "__main__":
    main()
