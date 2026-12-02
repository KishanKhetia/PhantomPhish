"""Campaign persistence for PhantomPhish.

Owns the single SQLite database used across the framework and models the three
objects a security-awareness simulation needs:

* campaigns   - a named exercise bound to one template
* recipients  - the in-scope people, each with an opaque tracking token (rid)
* events      - open / click / submit signals captured by the server

No plaintext passwords are ever written here. A "submit" event stores only a
salted hash and the length of whatever was typed (see SecurityManager).
"""

import json
import logging
import secrets
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlencode

DEFAULT_DB = "outputs/phantomphish.db"

logger = logging.getLogger("PhantomPhish.Campaign")


class CampaignManager:
    def __init__(self, db_path=DEFAULT_DB, security_manager=None):
        self.db_path = db_path
        self.security = security_manager
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    # ------------------------------------------------------------------ #
    # Schema
    # ------------------------------------------------------------------ #
    def _connect(self):
        # timeout: wait up to 30s for a competing writer instead of raising
        # "database is locked" and dropping the event. WAL lets readers and a
        # writer work concurrently, which matters under multiple gunicorn workers.
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA synchronous=NORMAL")
        return conn

    def init_db(self):
        conn = self._connect()
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS campaigns (
                id            TEXT PRIMARY KEY,
                name          TEXT NOT NULL,
                template      TEXT NOT NULL,
                landing_domain TEXT,
                status        TEXT DEFAULT 'draft',
                created_at    REAL
            );

            CREATE TABLE IF NOT EXISTS recipients (
                rid          TEXT PRIMARY KEY,
                campaign_id  TEXT NOT NULL,
                email_enc    BLOB,
                email_plain  TEXT,
                name         TEXT,
                created_at   REAL,
                FOREIGN KEY (campaign_id) REFERENCES campaigns(id)
            );

            CREATE TABLE IF NOT EXISTS events (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                campaign_id  TEXT,
                rid          TEXT,
                event_type   TEXT,
                timestamp    REAL,
                ip_address   TEXT,
                user_agent   TEXT,
                detail       TEXT,
                is_bot       INTEGER DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_events_campaign ON events(campaign_id);
            CREATE INDEX IF NOT EXISTS idx_recipients_campaign ON recipients(campaign_id);
            """
        )
        # Migrate databases created before is_bot existed.
        cols = [r["name"] for r in cur.execute("PRAGMA table_info(events)").fetchall()]
        if "is_bot" not in cols:
            cur.execute("ALTER TABLE events ADD COLUMN is_bot INTEGER DEFAULT 0")
        conn.commit()
        conn.close()

    # ------------------------------------------------------------------ #
    # Campaigns
    # ------------------------------------------------------------------ #
    def create_campaign(self, name, template, landing_domain="localhost:8080"):
        campaign_id = "c_" + secrets.token_urlsafe(6)
        conn = self._connect()
        conn.execute(
            "INSERT INTO campaigns (id, name, template, landing_domain, status, created_at)"
            " VALUES (?, ?, ?, ?, 'active', ?)",
            (campaign_id, name, template, landing_domain, time.time()),
        )
        conn.commit()
        conn.close()
        logger.info("Created campaign %s (%s) using template %s", campaign_id, name, template)
        return campaign_id

    def get_campaign(self, campaign_id):
        conn = self._connect()
        row = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
        conn.close()
        return dict(row) if row else None

    def list_campaigns(self):
        conn = self._connect()
        rows = conn.execute("SELECT * FROM campaigns ORDER BY created_at DESC").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def set_status(self, campaign_id, status):
        conn = self._connect()
        conn.execute("UPDATE campaigns SET status = ? WHERE id = ?", (status, campaign_id))
        conn.commit()
        conn.close()

    # ------------------------------------------------------------------ #
    # Recipients
    # ------------------------------------------------------------------ #
    def add_recipient(self, campaign_id, email, name=""):
        rid = "r_" + secrets.token_urlsafe(9)
        email_enc = self.security.encrypt_data(email) if self.security else None
        email_plain = None if self.security else email
        conn = self._connect()
        conn.execute(
            "INSERT INTO recipients (rid, campaign_id, email_enc, email_plain, name, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (rid, campaign_id, email_enc, email_plain, name, time.time()),
        )
        conn.commit()
        conn.close()
        return rid

    def add_recipients_bulk(self, campaign_id, recipients):
        """recipients: iterable of (email, name) tuples or plain email strings."""
        created = []
        for item in recipients:
            if isinstance(item, (tuple, list)):
                email, name = item[0], (item[1] if len(item) > 1 else "")
            else:
                email, name = item, ""
            created.append((self.add_recipient(campaign_id, email, name), email))
        return created

    def get_recipient(self, rid):
        conn = self._connect()
        row = conn.execute("SELECT * FROM recipients WHERE rid = ?", (rid,)).fetchone()
        conn.close()
        if not row:
            return None
        rec = dict(row)
        if rec.get("email_enc") and self.security:
            try:
                rec["email"] = self.security.decrypt_data(rec["email_enc"])
            except Exception:  # noqa: BLE001
                rec["email"] = "<decrypt-error>"
        else:
            rec["email"] = rec.get("email_plain")
        return rec

    def list_recipients(self, campaign_id):
        conn = self._connect()
        rows = conn.execute(
            "SELECT rid FROM recipients WHERE campaign_id = ?", (campaign_id,)
        ).fetchall()
        conn.close()
        return [self.get_recipient(r["rid"]) for r in rows]

    # ------------------------------------------------------------------ #
    # Events
    # ------------------------------------------------------------------ #
    def record_event(self, campaign_id, rid, event_type, ip="", user_agent="",
                     detail=None, is_bot=False):
        conn = self._connect()
        conn.execute(
            "INSERT INTO events (campaign_id, rid, event_type, timestamp, ip_address,"
            " user_agent, detail, is_bot) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                campaign_id,
                rid,
                event_type,
                time.time(),
                ip,
                user_agent,
                json.dumps(detail or {}),
                1 if is_bot else 0,
            ),
        )
        conn.commit()
        conn.close()

    def events_for_campaign(self, campaign_id):
        conn = self._connect()
        rows = conn.execute(
            "SELECT * FROM events WHERE campaign_id = ? ORDER BY timestamp", (campaign_id,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ #
    # Link generation
    # ------------------------------------------------------------------ #
    def generate_link(self, base_url, campaign_id, rid, scheme="http"):
        """Build the per-recipient tracking URL that goes into the lure email."""
        campaign = self.get_campaign(campaign_id)
        template = campaign["template"] if campaign else "email/Gmail"
        base = base_url.rstrip("/")
        if not base.startswith("http"):
            base = f"{scheme}://{base}"
        query = urlencode({"c": campaign_id, "r": rid})
        return f"{base}/{template}?{query}"
