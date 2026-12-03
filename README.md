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

- **Passwords are not stored by default.** A submission records only that a form
  was submitted, the length of the entry, and a salted hash — never the
  plaintext. Full credential capture is available but **off by default**; it must
  be deliberately enabled (`security.capture_credentials: true`) for engagements
  whose signed SOW requires it, and even then the password is stored encrypted at
  rest and auto-purged with the retention window. See
  [docs/SETUP.md](docs/SETUP.md#optional-full-credential-capture).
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

## Command cheat-sheet

Full workflow as run from a Kali/Parrot box, using three terminals (server,
tunnel, working). Replace `c_XXXX` with your campaign id and
`https://YOUR-TUNNEL.trycloudflare.com` with your public URL.

**One-time setup**
```bash
git clone https://github.com/KishanKhetia/PhantomPhish.git
cd PhantomPhish
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**In every new terminal**
```bash
cd PhantomPhish
source venv/bin/activate
export PHANTOMPHISH_AUTHORIZED=1
```

**Terminal 1 — delivery server** (leave running)
```bash
python phantom.py serve --host 0.0.0.0 --port 8080
```

**Terminal 2 — public tunnel** (copy the https URL it prints)
```bash
cloudflared tunnel --url http://localhost:8080
```

**Terminal 3 — do the work**
```bash
# Authorize the tunnel host once (scope check blocks unlisted domains).
# For a lab, a wildcard covers every ephemeral trycloudflare host:
python -c "import json,time;p='config/authorized_domains.json';d=json.load(open(p));d['*.trycloudflare.com']={'authorized_by':'lab','expires':int(time.time())+86400,'purpose':'test tunnel'};json.dump(d,open(p,'w'),indent=2)"

python phantom.py list-templates                       # see available lures

# Create a campaign (prints an id like c_ab12Cd)
python phantom.py campaign create --name "Q3 Finance Test" --template email/Outlook

# Add recipients — inline...
python phantom.py campaign add-recipients --campaign c_XXXX --emails alice@corp.com,bob@corp.com
# ...or from a file (email | email,Full Name | email,First,Last per line)
python phantom.py campaign add-recipients --campaign c_XXXX --file recipients.txt

# Generate each recipient's tracking link (use the TUNNEL url, not localhost)
python phantom.py campaign links --campaign c_XXXX --base-url https://YOUR-TUNNEL.trycloudflare.com

python phantom.py campaign list                        # list all campaigns
```

**Sending the lure emails (opt-in mail-merge helper)**
```bash
# Dry run first — prints what WOULD be sent, sends nothing:
python tools/send_lures.py --campaign c_XXXX \
    --template lure_emails/html/office365_password_expiry.html \
    --base-url https://YOUR-TUNNEL.trycloudflare.com

# Send for real — set SMTP creds in the env, then test on ONE recipient:
export SMTP_HOST=smtp.yourprovider.com SMTP_USER=you@dom.com SMTP_PASS=app_password MAIL_FROM=you@dom.com
python tools/send_lures.py --campaign c_XXXX \
    --template lure_emails/html/office365_password_expiry.html \
    --base-url https://YOUR-TUNNEL.trycloudflare.com --limit 1 --send
# drop --limit 1 to send to everyone once the single test looks right
```

**Watch results**
```bash
python phantom.py report --campaign c_XXXX                       # readable summary
python phantom.py report --campaign c_XXXX --json                # machine-readable
python phantom.py report --campaign c_XXXX --csv --out acme.csv  # client deliverable
python phantom.py dashboard                                      # read-only web view (loopback)
```

**Shortcut — quickstart (create + load recipients + print links in one shot)**
```bash
python phantom.py campaign quickstart \
    --name "Q3 Finance Test" --template email/Outlook \
    --file recipients.txt \
    --base-url https://YOUR-TUNNEL.trycloudflare.com
```

**Real-engagement serving via `wsgi.py` (gunicorn)**

For an actual engagement, run the app under gunicorn instead of the Flask dev
server. `wsgi.py` is the entry point — it enforces the authorization gate at
import, so a worker refuses to boot unless `PHANTOMPHISH_AUTHORIZED=1` is set.
Everything else (create / add-recipients / links / send / report) is unchanged;
only Terminal 1 differs.

```bash
# in the serving terminal
cd PhantomPhish
source venv/bin/activate
export PHANTOMPHISH_AUTHORIZED=1
pip install gunicorn                 # first time only

# A) Quick path — bind all interfaces (behind a cloudflared tunnel or on a LAN):
gunicorn --workers 2 --bind 0.0.0.0:8080 wsgi:application

# B) Production path — bind loopback and front it with a TLS reverse proxy
#    (nginx/Caddy terminates HTTPS; see docs/SETUP.md for the proxy config):
gunicorn --workers 2 --bind 127.0.0.1:8080 wsgi:application
```

`wsgi:application` means "the `application` object in `wsgi.py`" — that's the
WSGI callable gunicorn serves. `--workers 2` runs two worker processes (the
retention-cleanup loop is single-flight, so only one worker actually runs it).

Run it as a systemd service so it survives reboots and restarts on failure —
the unit file is in [docs/SETUP.md](docs/SETUP.md#fronting-with-a-reverse-proxy--tls-engagement-deployment).
Check it with:
```bash
sudo systemctl status phantomphish
sudo journalctl -u phantomphish -f      # live logs
```

**Useful flags**

| Flag | Where | What it does |
|------|-------|--------------|
| `--i-am-authorized` | `links`, `quickstart`, `send_lures` | Override the authorized-domains scope check for a one-off (logged). |
| `--allow-localhost` | `send_lures` | Permit `--send` against a loopback base (deliberate same-machine test only). |
| `--limit N` | `send_lures` | Only process the first N recipients — test safely. |
| `--host 0.0.0.0` | `serve` | Bind to all interfaces so other machines can reach it (real exercise). |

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
