"""Security, authorization and data-protection controls for PhantomPhish.

This module deliberately favours *safe-by-design* choices appropriate for an
authorized security-awareness simulation:

* Real passwords are never stored. A submission only records that a secret was
  entered, its length, and a salted hash so duplicate submissions can be
  correlated without ever retaining the plaintext.
* Target identifiers (the email a recipient typed) are encrypted at rest.
* A campaign cannot be launched unless the operator has explicitly acknowledged
  they are authorized to run it, and the deployment domain is on the
  authorized-domains allow-list.
"""

import hashlib
import hmac
import json
import logging
import os
import sqlite3
import time
from pathlib import Path

import yaml
from cryptography.fernet import Fernet


class AuthorizationError(Exception):
    """Raised when a simulation is attempted without proper authorization."""


class SecurityManager:
    def __init__(self, config):
        self.config = config or {}
        self.logger = logging.getLogger("PhantomPhish.Security")
        self.encryptor = self._setup_encryption()
        self._hash_salt = self._setup_hash_salt()

    # ------------------------------------------------------------------ #
    # Encryption key management
    # ------------------------------------------------------------------ #
    def _setup_encryption(self):
        """Initialize Fernet encryption, replacing insecure/placeholder keys."""
        key = self.config.get("security", {}).get("encryption_key")

        if not key or key == "change_this_to_a_secure_random_key":
            new_key = Fernet.generate_key().decode()
            self._update_config_key(new_key)
            self.logger.warning("Placeholder encryption key replaced with a new secure key")
            return Fernet(new_key.encode())

        try:
            return Fernet(key.encode())
        except Exception as e:  # noqa: BLE001 - want to recover, not crash
            self.logger.error("Invalid encryption key (%s); generating a new one", e)
            new_key = Fernet.generate_key().decode()
            self._update_config_key(new_key)
            return Fernet(new_key.encode())

    def _setup_hash_salt(self):
        """A per-deployment salt so submission hashes are not globally reversible."""
        salt = self.config.get("security", {}).get("hash_salt")
        if not salt:
            salt = os.urandom(16).hex()
            self.config.setdefault("security", {})["hash_salt"] = salt
            self._persist_config()
        return salt.encode()

    def _update_config_key(self, new_key):
        self.config.setdefault("security", {})["encryption_key"] = new_key
        self._persist_config()

    def _persist_config(self):
        """Persist generated secrets to the gitignored local override file.

        The committed config/config.yaml keeps only the placeholder key. Real
        secrets live in config/config.local.yaml (gitignored), which the engine
        merges over config.yaml at load time. This makes it impossible to leak a
        live key by committing the template.
        """
        local_path = Path("config/config.local.yaml")
        local = {}
        if local_path.exists():
            with open(local_path, "r", encoding="utf-8") as f:
                local = yaml.safe_load(f) or {}
        local.setdefault("security", {})
        local["security"]["encryption_key"] = self.config["security"].get("encryption_key")
        if self.config["security"].get("hash_salt"):
            local["security"]["hash_salt"] = self.config["security"].get("hash_salt")

        local_path.parent.mkdir(exist_ok=True)
        header = (
            "# PhantomPhish local secrets - AUTO-GENERATED. DO NOT COMMIT.\n"
            "# Gitignored; overrides config/config.yaml at runtime.\n"
        )
        with open(local_path, "w", encoding="utf-8") as f:
            f.write(header)
            yaml.dump(local, f, default_flow_style=False, sort_keys=False)

    # ------------------------------------------------------------------ #
    # Data protection helpers
    # ------------------------------------------------------------------ #
    def encrypt_data(self, data):
        if isinstance(data, str):
            data = data.encode()
        return self.encryptor.encrypt(data)

    def decrypt_data(self, encrypted_data):
        return self.encryptor.decrypt(encrypted_data).decode()

    def hash_secret(self, secret):
        """Return a non-reversible fingerprint of a submitted secret.

        We store this instead of the password itself. It lets an analyst see
        whether the same value was submitted twice (e.g. a real credential vs a
        joke entry) without ever holding the plaintext.
        """
        if secret is None:
            secret = ""
        digest = hmac.new(self._hash_salt, secret.encode(), hashlib.sha256).hexdigest()
        return digest

    # ------------------------------------------------------------------ #
    # Authorization
    # ------------------------------------------------------------------ #
    def require_authorization(self):
        """Gate that must pass before any campaign/server starts.

        Authorization is granted only when the operator has explicitly
        acknowledged it, either in config (`security.authorization_acknowledged:
        true`) or via the PHANTOMPHISH_AUTHORIZED=1 environment variable.
        """
        env_ack = os.environ.get("PHANTOMPHISH_AUTHORIZED", "").strip() in {"1", "true", "yes"}
        cfg_ack = bool(self.config.get("security", {}).get("authorization_acknowledged"))
        if not (env_ack or cfg_ack):
            raise AuthorizationError(
                "Refusing to start: no authorization on record.\n"
                "PhantomPhish only runs authorized, in-scope security-awareness "
                "simulations. Confirm you have written permission for the target "
                "population, then set 'authorization_acknowledged: true' under "
                "'security' in config/config.yaml (or export "
                "PHANTOMPHISH_AUTHORIZED=1)."
            )
        return True

    def load_authorized_domains(self, path="config/authorized_domains.json"):
        p = Path(path)
        if not p.exists():
            return {}
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            self.logger.error("Could not read authorized domains: %s", e)
            return {}

    def is_domain_authorized(self, domain, path="config/authorized_domains.json"):
        """True if `domain` is explicitly authorized and not expired."""
        ok, _ = self.check_domain_authorization(domain, path)
        return ok

    def check_domain_authorization(self, domain, path="config/authorized_domains.json"):
        """Return (authorized: bool, reason: str) for a landing domain.

        A domain is authorized if it is loopback, listed explicitly, or matched
        by a wildcard entry like "*.trycloudflare.com" - and, if the entry has an
        'expires' timestamp, that time has not passed.
        """
        if not domain:
            return False, "no landing domain given"
        domain = domain.split(":")[0].lower().strip()
        # Loopback is always allowed for local testing.
        if domain in {"localhost", "127.0.0.1", "0.0.0.0", "::1"}:
            return True, "loopback (always allowed)"

        domains = self.load_authorized_domains(path)
        entry = domains.get(domain)
        if not isinstance(entry, dict):
            # Wildcard entries: "*.example.com" authorizes any subdomain.
            for key, val in domains.items():
                if (key.startswith("*.") and isinstance(val, dict)
                        and domain.endswith(key[1:])):
                    entry = val
                    break
        if not isinstance(entry, dict):
            return False, f"'{domain}' is not in the authorized-domains list"

        expires = entry.get("expires")
        if expires is not None and time.time() > float(expires):
            self.logger.warning("Authorization for %s has expired", domain)
            return False, f"authorization for '{domain}' has expired"
        return True, "authorized"

    # ------------------------------------------------------------------ #
    # Retention
    # ------------------------------------------------------------------ #
    def cleanup_old_data(self, db_path="outputs/phantomphish.db"):
        """Remove event data older than the configured retention period."""
        if not self.config.get("security", {}).get("auto_cleanup", True):
            return 0
        if not Path(db_path).exists():
            return 0

        retention_hours = self.config.get("general", {}).get("data_retention_hours", 720)
        cutoff = time.time() - (retention_hours * 3600)
        try:
            conn = sqlite3.connect(db_path, timeout=30)
            cur = conn.cursor()
            cur.execute("PRAGMA busy_timeout=30000")
            cur.execute("DELETE FROM events WHERE timestamp < ?", (cutoff,))
            deleted = cur.rowcount
            conn.commit()
            conn.close()
            if deleted > 0:
                self.logger.info("Cleaned up %d old event records", deleted)
            return deleted
        except sqlite3.Error as e:
            self.logger.error("Data cleanup failed: %s", e)
            return 0
