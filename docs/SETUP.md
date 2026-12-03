# Setup & Walkthrough

## Requirements

- Python 3.10+ (developed/tested on 3.13)
- The packages in [`requirements.txt`](../requirements.txt)

## Installation

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

On first run PhantomPhish will:

- generate a Fernet encryption key and a per-deployment hash salt into
  `config/config.yaml` (replacing the placeholder),
- create the SQLite database at `outputs/phantomphish.db`,
- create `logs/phantomphish.log`.

## Configuration (`config/config.yaml`)

| Key | Meaning |
|-----|---------|
| `general.bind_host` | Interface the server binds to. Defaults to `127.0.0.1`; set to `0.0.0.0` only for a real, authorized exercise. |
| `general.default_port` | Default server port (8080). |
| `general.data_retention_hours` | Captured events older than this are auto-purged (default 720 = 30 days). Keep it longer than your engagement window. |
| `simulation.training_redirect` | Where a recipient lands after submitting. Defaults to the built-in `/training` page; can point to an external LMS module. |
| `security.authorization_acknowledged` | **Must be `true`** (or `PHANTOMPHISH_AUTHORIZED=1`) or the server refuses to start. |
| `security.auto_cleanup` | Enables the retention purge. |

Authorized landing domains live in
[`config/authorized_domains.json`](../config/authorized_domains.json).

## Full walkthrough

```bash
# 0. Acknowledge authorization (see docs/ETHICS.md)
export PHANTOMPHISH_AUTHORIZED=1        # or set the config flag

# 1. Pick a template
python phantom.py list-templates

# 2. Create a campaign (returns an id like c_ab12Cd)
python phantom.py campaign create \
    --name "Q3 Finance Test" \
    --template email/Outlook \
    --landing-domain phish.yourlab.example

# 3. Add the in-scope recipients
python phantom.py campaign add-recipients \
    --campaign c_ab12Cd \
    --emails alice@corp.com,bob@corp.com
#   ...or from a file (one email per line):
python phantom.py campaign add-recipients --campaign c_ab12Cd --file people.txt

# 4. Generate each recipient's unique tracking link
python phantom.py campaign links --campaign c_ab12Cd --base-url phish.yourlab.example
#   Put each link into that recipient's lure email (send via your own,
#   authorized mail infrastructure — PhantomPhish does not send mail for you).

# 5. Run the delivery server
python phantom.py serve --port 8080
#   (bind to 0.0.0.0 only for a real exercise: --host 0.0.0.0)

# 6. Track results
python phantom.py report --campaign c_ab12Cd
python phantom.py report --campaign c_ab12Cd --json   # machine-readable
python phantom.py report --campaign c_ab12Cd --csv --out acme_results.csv  # client deliverable
python phantom.py dashboard                            # read-only web view (loopback)
```

The CSV export gives one row per recipient with full named attribution
(name, email, opened/clicked/submitted, timestamps, source IP, user-agent) —
the "who fell for it" list clients typically want in the engagement report. It
never contains a password value.

## Sending the lure emails

PhantomPhish's core does **not** send email — sending is left to your own
authorized mail infrastructure. You can paste each recipient's generated link
into a message by hand, or use the **opt-in mail-merge helper**.

### Opt-in mailer: `tools/send_lures.py`

Personalizes a lure template per recipient (`{{firstname}}`/`{{lastname}}`/
`{{name}}`/`{{email}}`/`{{link}}`/`{{pixel}}`) and sends via SMTP **you**
configure. Safeguards: dry-run by default, credentials only from environment
variables, and the same authorization gate as the server.

```bash
# 1) Dry run - prints exactly what WOULD be sent, sends nothing:
python tools/send_lures.py --campaign c_XXXX \
    --template lure_emails/html/office365_password_expiry.html \
    --base-url https://login.yourdomain.com

# 2) Send for real - authorize, set SMTP creds, and test on ONE recipient first:
export PHANTOMPHISH_AUTHORIZED=1
export SMTP_HOST=smtp.yourprovider.com SMTP_USER=you@dom.com SMTP_PASS=app_password MAIL_FROM=you@dom.com
python tools/send_lures.py --campaign c_XXXX \
    --template lure_emails/html/office365_password_expiry.html \
    --base-url https://login.yourdomain.com --limit 1 --send
```

Credentials are never stored or committed — they live only in your shell's
environment. Keep the sending domain within your authorized scope.

## Data & cleanup

- All data lives in `outputs/phantomphish.db` (SQLite). Recipient emails are
  encrypted at rest; passwords are not stored unless credential capture is
  explicitly enabled (see below).
- Events auto-purge after `data_retention_hours`.
- To wipe everything for an engagement, stop the server and delete
  `outputs/phantomphish.db`.

## Optional: full credential capture

By default a submit records only that a form was submitted, the password
**length**, and a salted **fingerprint** — never the plaintext. For engagements
whose signed scope explicitly requires demonstrated credential capture, you can
turn on full capture:

```yaml
# config/config.yaml
security:
  capture_credentials: true
```

When enabled:

- The submitted password is stored **encrypted at rest** (Fernet) in the events
  table — the plaintext is never written to disk.
- It is decrypted for display only in the operator's `report` output
  (`--csv` gains a `password` column) and the loopback-only dashboard.
- It auto-purges with `data_retention_hours` like any other event data.
- The server logs a loud warning at startup while capture is on.

> ⚠️ **This makes you the custodian of real, working credentials.** Enable it
> only when your authorization covers it. The encryption key lives in
> `config/config.local.yaml` on the same host, so encryption-at-rest protects the
> database file if it is copied off the box, not against someone with the whole
> host. Purge the data (delete `outputs/phantomphish.db`) as soon as the
> engagement's reporting is done, and never commit it anywhere.

## Running on Kali / Parrot Linux

Both are Debian-based, so the steps are identical. Note that recent releases
follow PEP 668 and block system-wide `pip`, so a virtualenv is required.

```bash
git clone https://github.com/KishanKhetia/PhantomPhish.git
cd PhantomPhish

sudo apt install -y python3-venv        # usually already present
python3 -m venv venv
source venv/bin/activate                # do this in every new terminal
pip install -r requirements.txt

export PHANTOMPHISH_AUTHORIZED=1         # or set the config flag
python phantom.py list-templates
python -m pytest                         # optional sanity check
python phantom.py serve --port 8080      # http://127.0.0.1:8080/email/Gmail
```

To let target machines reach the page during an engagement, bind to all
interfaces and open the port:

```bash
python phantom.py serve --host 0.0.0.0 --port 8080
sudo ufw allow 8080/tcp                  # if ufw is active
```

Add the engagement's landing domain to `config/authorized_domains.json` (with an
`expires` timestamp). Loopback is always allowed; other hosts must be listed.

## Fronting with a reverse proxy + TLS (engagement deployment)

The built-in Flask server is a dev server and should not face the internet
directly. For a real, authorized external engagement, run the app under a WSGI
server bound to loopback and put a reverse proxy in front to terminate TLS.

**1. Run the app with gunicorn** (the `wsgi.py` entry point enforces the
authorization gate, so gunicorn cannot bypass it):

```bash
source venv/bin/activate
pip install gunicorn
export PHANTOMPHISH_AUTHORIZED=1
gunicorn --workers 2 --bind 127.0.0.1:8080 wsgi:application
```

Optionally run it as a service (`/etc/systemd/system/phantomphish.service`):

```ini
[Unit]
Description=PhantomPhish
After=network.target

[Service]
WorkingDirectory=/opt/PhantomPhish
Environment=PHANTOMPHISH_AUTHORIZED=1
ExecStart=/opt/PhantomPhish/venv/bin/gunicorn --workers 2 --bind 127.0.0.1:8080 wsgi:application
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

**2a. Caddy** (automatic Let's Encrypt TLS — simplest):

```
phish.yourlab.example {
    reverse_proxy 127.0.0.1:8080
}
```

**2b. nginx** (with certbot for TLS):

```nginx
server {
    listen 443 ssl;
    server_name phish.yourlab.example;

    ssl_certificate     /etc/letsencrypt/live/phish.yourlab.example/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/phish.yourlab.example/privkey.pem;

    location / {
        proxy_pass         http://127.0.0.1:8080;
        proxy_set_header   Host $host;
        proxy_set_header   X-Real-IP $remote_addr;
        proxy_set_header   X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
    }
}
```

Remember to add `phish.yourlab.example` to `config/authorized_domains.json`, and
only stand this up within your authorized scope and engagement window.

## Running the tests

```bash
pip install pytest
python -m pytest
```
