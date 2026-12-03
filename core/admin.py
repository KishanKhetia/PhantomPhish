"""Optional read-only reporting dashboard.

Binds to loopback only. Shows live campaign metrics in the browser so an
operator doesn't have to re-run the CLI report. It exposes no controls that
could start or alter a campaign, and never displays credentials.

Run with:  python phantom.py --dashboard
"""

import html
import logging

from flask import Flask, abort

from campaign_manager import CampaignManager
from core.reporting import ReportBuilder
from core.security import SecurityManager

logger = logging.getLogger("PhantomPhish.Admin")


def create_dashboard(config):
    app = Flask(__name__)
    security = SecurityManager(config)
    campaigns = CampaignManager(security_manager=security)
    reports = ReportBuilder(campaigns)

    @app.route("/")
    def index():
        rows = "".join(
            f'<tr><td><a href="/campaign/{c["id"]}">{c["name"]}</a></td>'
            f'<td>{c["template"]}</td><td>{c["status"]}</td></tr>'
            for c in campaigns.list_campaigns()
        )
        return _PAGE.format(
            body=f"<h1>PhantomPhish campaigns</h1><table>"
            f"<tr><th>Name</th><th>Template</th><th>Status</th></tr>{rows}</table>"
        )

    @app.route("/campaign/<campaign_id>")
    def campaign(campaign_id):
        report = reports.build(campaign_id)
        if report is None:
            abort(404)
        t = report["totals"]
        captured = t.get("credentials_captured", 0)
        pw_header = "<th>Password</th>" if captured else ""
        rrows = "".join(
            f"<tr><td>{e.get('email')}</td><td>{_b(e['opened'])}</td>"
            f"<td>{_b(e['clicked'])}</td><td>{_b(e['submitted'])}</td>"
            + (f"<td><code>{_esc(e.get('password'))}</code></td>" if captured else "")
            + "</tr>"
            for e in report["recipients"].values()
        )
        if captured:
            footer = ("<p><strong>Credential capture is ENABLED.</strong> These are real "
                      "submitted passwords — handle per your authorization and purge "
                      "them when the engagement ends.</p>")
        else:
            footer = "<p><em>Passwords are not stored (salted fingerprint + length only).</em></p>"
        body = (
            f"<a href='/'>&larr; all campaigns</a>"
            f"<h1>{report['campaign']['name']}</h1>"
            f"<p>Recipients: {t['recipients']} &middot; "
            f"Opened: {t['opened']} ({t['open_rate']}%) &middot; "
            f"Clicked: {t['clicked']} ({t['click_rate']}%) &middot; "
            f"Submitted: {t['submitted']} ({t['submit_rate']}%)</p>"
            f"<table><tr><th>Recipient</th><th>Open</th><th>Click</th>"
            f"<th>Submit</th>{pw_header}</tr>{rrows}</table>"
            f"{footer}"
        )
        return _PAGE.format(body=body)

    return app


def run_dashboard(config, host="127.0.0.1", port=5000):
    app = create_dashboard(config)
    print(f"  PhantomPhish dashboard (read-only) on http://{host}:{port}")
    app.run(host=host, port=port, debug=False)


def _b(flag):
    return "&#10003;" if flag else "&mdash;"


def _esc(value):
    return html.escape(value) if value else "&mdash;"


_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<title>PhantomPhish dashboard</title><style>
body{{font-family:system-ui,Arial,sans-serif;margin:40px;color:#1a1a2e;}}
table{{border-collapse:collapse;margin-top:16px;width:100%;}}
th,td{{border:1px solid #ddd;padding:8px 12px;text-align:left;}}
th{{background:#1a1a2e;color:#fff;}}
a{{color:#6c3fc5;}}
</style></head><body>{body}</body></html>"""
