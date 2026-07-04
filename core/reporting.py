"""Campaign reporting.

Turns raw events into the metrics an awareness programme reports on: how many
recipients opened the lure, clicked through, and ultimately submitted
credentials - plus a per-recipient breakdown. No secrets are exposed.
"""

import csv
import io
import json
from datetime import datetime


class ReportBuilder:
    def __init__(self, campaign_manager):
        self.cm = campaign_manager

    def build(self, campaign_id):
        campaign = self.cm.get_campaign(campaign_id)
        if not campaign:
            return None

        recipients = self.cm.list_recipients(campaign_id)
        events = self.cm.events_for_campaign(campaign_id)

        by_recipient = {}
        for rec in recipients:
            by_recipient[rec["rid"]] = {
                "email": rec.get("email"),
                "name": rec.get("name"),
                "opened": False,
                "clicked": False,
                "submitted": False,
                "first_open": None,
                "first_click": None,
                "submit_time": None,
                "ip": None,
                "user_agent": None,
            }

        for ev in events:
            rid = ev["rid"]
            entry = by_recipient.setdefault(
                rid,
                {
                    "email": None, "name": None, "opened": False, "clicked": False,
                    "submitted": False, "first_open": None, "first_click": None,
                    "submit_time": None, "ip": None, "user_agent": None,
                },
            )
            ts = ev["timestamp"]
            if ev["event_type"] == "open":
                entry["opened"] = True
                entry["first_open"] = entry["first_open"] or ts
            elif ev["event_type"] == "click":
                entry["clicked"] = True
                entry["first_click"] = entry["first_click"] or ts
            elif ev["event_type"] == "submit":
                entry["submitted"] = True
                entry["submit_time"] = ts
                entry["ip"] = ev["ip_address"]
                entry["user_agent"] = ev["user_agent"]

        total = len(by_recipient) or 0
        opened = sum(1 for e in by_recipient.values() if e["opened"])
        clicked = sum(1 for e in by_recipient.values() if e["clicked"])
        submitted = sum(1 for e in by_recipient.values() if e["submitted"])

        def pct(n):
            return round((n / total) * 100, 1) if total else 0.0

        return {
            "campaign": campaign,
            "totals": {
                "recipients": total,
                "opened": opened,
                "clicked": clicked,
                "submitted": submitted,
                "open_rate": pct(opened),
                "click_rate": pct(clicked),
                "submit_rate": pct(submitted),
            },
            "recipients": by_recipient,
        }

    def render_text(self, campaign_id):
        report = self.build(campaign_id)
        if report is None:
            return f"No campaign found with id {campaign_id}"

        c = report["campaign"]
        t = report["totals"]
        created = datetime.fromtimestamp(c["created_at"]).strftime("%Y-%m-%d %H:%M")
        lines = [
            "=" * 60,
            f"  Campaign report: {c['name']}",
            f"  ID: {c['id']}   Template: {c['template']}",
            f"  Created: {created}   Status: {c['status']}",
            "=" * 60,
            "",
            f"  Recipients : {t['recipients']}",
            f"  Opened     : {t['opened']:>4}  ({t['open_rate']}%)",
            f"  Clicked    : {t['clicked']:>4}  ({t['click_rate']}%)",
            f"  Submitted  : {t['submitted']:>4}  ({t['submit_rate']}%)",
            "",
            "  Per-recipient:",
            f"  {'name':<20} {'email':<28} {'open':>5} {'click':>6} {'submit':>7}  {'submitted at':<19}",
            "  " + "-" * 90,
        ]
        for entry in report["recipients"].values():
            name = (entry.get("name") or "")[:20]
            email = (entry.get("email") or "<unknown>")[:28]
            submitted_at = _fmt(entry.get("submit_time"))
            lines.append(
                f"  {name:<20} {email:<28} {_mark(entry['opened']):>5} "
                f"{_mark(entry['clicked']):>6} {_mark(entry['submitted']):>7}  {submitted_at:<19}"
            )
        lines.append("")
        lines.append("  Note: submitted passwords are never stored - only a")
        lines.append("  salted fingerprint and length are retained.")
        return "\n".join(lines)

    def render_json(self, campaign_id):
        report = self.build(campaign_id)
        return json.dumps(report, indent=2, default=str)

    def render_csv(self, campaign_id):
        """Client-deliverable CSV: one row per recipient with full attribution."""
        report = self.build(campaign_id)
        if report is None:
            return ""
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "name", "email", "opened", "clicked", "submitted",
            "first_open", "first_click", "submitted_at", "ip_address", "user_agent",
        ])
        for entry in report["recipients"].values():
            writer.writerow([
                entry.get("name") or "",
                entry.get("email") or "",
                entry["opened"], entry["clicked"], entry["submitted"],
                _fmt(entry.get("first_open")), _fmt(entry.get("first_click")),
                _fmt(entry.get("submit_time")),
                entry.get("ip") or "", entry.get("user_agent") or "",
            ])
        return buf.getvalue()


def _mark(flag):
    return "yes" if flag else "-"


def _fmt(ts):
    if not ts:
        return ""
    return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M:%S")
