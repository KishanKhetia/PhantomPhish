# PhantomPhish

A framework for running and measuring **authorized** phishing-simulation
exercises as part of a security-awareness programme.

PhantomPhish serves realistic lure pages, tracks who opens, clicks and submits,
and then teaches — every recipient who "falls for it" lands on a debrief page
explaining what happened and how to spot the next one. It is built for the same
job as tools like GoPhish or KnowBe4: helping an organization understand and
reduce its human attack surface.

> ⚠️ **Authorized use only.** This tool is for simulations you have written
> permission to run against your own organization or a client under a signed
> engagement. See [docs/ETHICS.md](docs/ETHICS.md). It will not start until you
> acknowledge authorization.

## What makes this safe-by-design

Unlike real attacker tooling, PhantomPhish is deliberately built to be safe and
defensible:

- **Passwords are never stored.** A submission records only that a form was
  submitted, the length of the entry, and a salted hash — never the plaintext.
- **Recipients are taught, not just measured.** After submitting, users are
  redirected to a built-in training/debrief page.
- **Hard authorization gate.** The server refuses to start unless you have
  acknowledged authorization.
- **Enforced engagement scope.** Generating links or sending lures against a
  landing domain that isn't in [`config/authorized_domains.json`](config/authorized_domains.json)
  (or whose authorization has expired) is refused, unless you explicitly
  override with `--i-am-authorized` (which is logged). Loopback is always
  allowed for local testing.
- **Clearly marked traffic.** Every page carries an `X-PhantomPhish-Simulation`
  header and an HTML source comment identifying it as a simulation.
- **No evasion, no MFA-bypass.** Detection-evasion and adversary-in-the-middle
  (Evilginx2/Modlishka-style) capabilities are intentionally **not** implemented
  — see [core/evasion.py](core/evasion.py) and [modules/](modules/).
- **Automatic data retention limits.** Captured events auto-purge after a
  configurable window (default 30 days).

## Quick start

```bash
python -m venv venv
venv\Scripts\activate          # Windows  (source venv/bin/activate on *nix)
pip install -r requirements.txt

# 1. Authorize the exercise (see docs/ETHICS.md), then in config/config.yaml set:
#      security.authorization_acknowledged: true
#    or export PHANTOMPHISH_AUTHORIZED=1

# 2. See available lure templates
python phantom.py list-templates

# Fast path: create a campaign, load recipients.sample.txt, and print links + next steps
python phantom.py campaign quickstart --name "Q3 Finance Test" --template email/Outlook

# ...or do it step by step:
# 3. Create a campaign
python phantom.py campaign create --name "Q3 Finance Test" --template email/Outlook

# 4. Add recipients (in-scope, authorized people only)
python phantom.py campaign add-recipients --campaign c_XXXX --emails a@corp.com,b@corp.com

# 5. Generate the per-recipient tracking links to put in your lure email
python phantom.py campaign links --campaign c_XXXX --base-url phish.yourlab.example

# 6. Run the delivery server
python phantom.py serve --port 8080

# 7. Watch results
python phantom.py report --campaign c_XXXX
python phantom.py dashboard        # optional read-only web dashboard (loopback)
```

## How tracking works

Each recipient gets an opaque token (`rid`) embedded in their link:

```
http://<host>/email/Outlook?c=<campaign_id>&r=<recipient_id>
```

- Loading the page fires a 1×1 pixel → **open** event.
- The page being served → **click** event.
- Submitting the form → **submit** event (password discarded), then redirect to
  `/training`.

Metrics roll up into open / click / submit rates per campaign and per recipient.

## Project layout

```
phantom.py              CLI entry point
wsgi.py                 WSGI entry point for gunicorn/uWSGI (keeps the auth gate)
campaign_manager.py     Campaign / recipient / event persistence (SQLite)
core/
  engine.py             Orchestration + config + retention cleanup
  server.py             Flask delivery server (tracking + training redirect)
  security.py           Encryption, authorization gate, safe secret handling
  template_manager.py   Template discovery + per-request tracking injection
  reporting.py          Campaign metrics / reports
  admin.py              Optional read-only reporting dashboard (loopback)
  evasion.py            Neutralised no-op (evasion intentionally unsupported)
modules/                Third-party integration stubs (AiTM tools NOT integrated)
templates/              Lure landing templates + _training debrief page
lure_emails/            Lure email copy — plain-text .md + branded html/ (personalized)
tools/build_templates.py    Regenerates the branded landing templates
tools/build_lure_emails.py  Regenerates the branded HTML lure emails
tools/send_lures.py         Opt-in mail-merge sender (dry-run default, env creds)
config/                 config.yaml, authorized_domains.json, allowed_ips.txt
docs/                   ETHICS.md, SETUP.md, TEMPLATES.md
tests/                  pytest suite
```

## Documentation

- [docs/ETHICS.md](docs/ETHICS.md) — authorization, rules of engagement, boundaries
- [docs/SETUP.md](docs/SETUP.md) — installation and a full walkthrough
- [docs/TEMPLATES.md](docs/TEMPLATES.md) — how templates and tracking work

## Tests

```bash
pip install pytest
python -m pytest
```
