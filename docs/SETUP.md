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
| `general.data_retention_hours` | Captured events older than this are auto-purged (default 24). |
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

## Sending the lure email

PhantomPhish intentionally does **not** send email. Use your own authorized
mail server / gateway and paste each recipient's generated link into their
message. The open-tracking pixel loads automatically when the page renders.
Keep the sending domain within your authorized scope.

## Data & cleanup

- All data lives in `outputs/phantomphish.db` (SQLite). Recipient emails are
  encrypted; passwords are never stored.
- Events auto-purge after `data_retention_hours`.
- To wipe everything for an engagement, stop the server and delete
  `outputs/phantomphish.db`.

## Running the tests

```bash
pip install pytest
python -m pytest
```
