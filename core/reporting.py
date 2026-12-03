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

        def _blank(email=None, name=None):
            return {
                "email": email, "name": name,
                "opened": False, "clicked": False, "submitted": False,
                "first_open": None, "first_click": None, "submit_time": None,
                "ip": None, "user_agent": None,
                "automated_hits": 0,   # scanner/bot hits (not counted as human activity)
                "password": None,      # only populated if credential capture was ON
            }

        def _decrypt_password(detail_json):
            """Return the captured plaintext password if present, else None.
            Only non-None when the server ran with capture_credentials enabled."""
            try:
                detail = json.loads(detail_json or "{}")
            except (ValueError, TypeError):
                return None
            enc = detail.get("password_enc")
            if not enc:
                return None
            sec = getattr(self.cm, "security", None)
            if not sec:
                return None
            try:
                return sec.decrypt_data(enc.encode() if isinstance(enc, str) else enc)
            except Exception:  # noqa: BLE001
                return "<decrypt-error>"

        by_recipient = {}
        for rec in recipients:
            by_recipient[rec["rid"]] = _blank(rec.get("email"), rec.get("name"))

        # Device attribution (ip/user_agent) prefers the strongest human signal:
        # submit > click > open, latest within a rank wins. So a recipient who
        # clicked but never submitted still gets their IP/UA from the click.
        _RANK = {"open": 1, "click": 2, "submit": 3}
        attr_rank = {}

        for ev in events:
            rid = ev["rid"]
            entry = by_recipient.setdefault(rid, _blank())
            ts = ev["timestamp"]
            etype = ev["event_type"]

            # Flag automated scanner traffic instead of counting it as a person.
            if ev["is_bot"] if "is_bot" in ev.keys() else False:
                entry["automated_hits"] += 1
                continue

            if etype == "open":
                entry["opened"] = True
                entry["first_open"] = entry["first_open"] or ts
            elif etype == "click":
                entry["clicked"] = True
                entry["first_click"] = entry["first_click"] or ts
            elif etype == "submit":
                entry["submitted"] = True
                entry["submit_time"] = ts
                pw = _decrypt_password(ev["detail"] if "detail" in ev.keys() else None)
                if pw is not None:
                    entry["password"] = pw

            rank = _RANK.get(etype, 0)
            if rank and rank >= attr_rank.get(rid, 0) and ev["ip_address"]:
                entry["ip"] = ev["ip_address"]
                entry["user_agent"] = ev["user_agent"]
                attr_rank[rid] = rank

        total = len(by_recipient) or 0
        opened = sum(1 for e in by_recipient.values() if e["opened"])
        clicked = sum(1 for e in by_recipient.values() if e["clicked"])
        submitted = sum(1 for e in by_recipient.values() if e["submitted"])
        automated_events = sum(e["automated_hits"] for e in by_recipient.values())
        recipients_with_bots = sum(1 for e in by_recipient.values() if e["automated_hits"])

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
                "automated_events_flagged": automated_events,
                "recipients_with_automated_hits": recipients_with_bots,
                "credentials_captured": sum(
                    1 for e in by_recipient.values() if e["password"]),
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
            f"  Rates count human activity only. Automated scanner hits flagged and"
            f" excluded: {t['automated_events_flagged']} "
            f"(across {t['recipients_with_automated_hits']} recipient(s)).",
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
        if t.get("credentials_captured"):
            lines.append("  Captured credentials (credential capture was ENABLED):")
            lines.append(f"  {'email':<32} {'password':<24}")
            lines.append("  " + "-" * 56)
            for entry in report["recipients"].values():
                if entry.get("password"):
                    email = (entry.get("email") or "<unknown>")[:32]
                    lines.append(f"  {email:<32} {entry['password']:<24}")
            lines.append("")
            lines.append("  !! These are real submitted credentials. Handle per your")
            lines.append("  !! authorization and purge them when the engagement ends.")
        else:
            lines.append("  Note: submitted passwords are not stored - only a")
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
            "automated_hits", "password",
        ])
        for entry in report["recipients"].values():
            writer.writerow([
                entry.get("name") or "",
                entry.get("email") or "",
                entry["opened"], entry["clicked"], entry["submitted"],
                _fmt(entry.get("first_open")), _fmt(entry.get("first_click")),
                _fmt(entry.get("submit_time")),
                entry.get("ip") or "", entry.get("user_agent") or "",
                entry.get("automated_hits", 0),
                entry.get("password") or "",
            ])
        return buf.getvalue()


def _mark(flag):
    return "yes" if flag else "-"


def _fmt(ts):
    if not ts:
        return ""
    return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M:%S")
