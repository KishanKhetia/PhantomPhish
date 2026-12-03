"""PhantomPhish orchestration engine.

Loads configuration, wires the subsystems together (security, templates,
campaigns, reporting, server) and runs background retention cleanup.
"""

import logging
import threading
import time
from pathlib import Path

import yaml

from campaign_manager import CampaignManager
from core.reporting import ReportBuilder
from core.security import SecurityManager
from core.server import PhantomServer
from core.template_manager import TemplateManager

DEFAULT_CONFIG = {
    "general": {
        "debug": False,
        # 30 days: long enough to outlast a multi-week engagement. Lower it only
        # if you have a reason to purge sooner; too-short a window silently
        # deletes results mid-engagement.
        "data_retention_hours": 720,
        "default_port": 8080,
        "bind_host": "127.0.0.1",
    },
    "simulation": {
        "training_redirect": "/training",
    },
    "security": {
        "auto_cleanup": True,
        "authorization_acknowledged": False,
        "capture_credentials": False,
        "encryption_key": "change_this_to_a_secure_random_key",
    },
}


class PhantomEngine:
    def __init__(self):
        self.config = self.load_config()
        self.setup_logging()
        self.security = SecurityManager(self.config)
        self.campaigns = CampaignManager(security_manager=self.security)
        self.templates = TemplateManager()
        self.reports = ReportBuilder(self.campaigns)
        self._cleanup_lock_fd = None
        # Note: the cleanup scheduler is NOT started here. Read-only CLI commands
        # (report, list, links) don't need a purge thread. It is started only by
        # the serving process (start_server / wsgi.py).

    # ------------------------------------------------------------------ #
    # Config & logging
    # ------------------------------------------------------------------ #
    def load_config(self):
        config_path = Path("config/config.yaml")
        if not config_path.exists():
            config_path.parent.mkdir(exist_ok=True)
            with open(config_path, "w", encoding="utf-8") as f:
                yaml.dump(DEFAULT_CONFIG, f, default_flow_style=False, sort_keys=False)
        with open(config_path, "r", encoding="utf-8") as f:
            loaded = yaml.safe_load(f) or {}
        # Merge defaults so missing sections never crash the app.
        merged = _deep_merge(DEFAULT_CONFIG, loaded)

        # Layer the gitignored local override (generated secrets) on top.
        local_path = Path("config/config.local.yaml")
        if local_path.exists():
            with open(local_path, "r", encoding="utf-8") as f:
                local = yaml.safe_load(f) or {}
            merged = _deep_merge(merged, local)
        return merged

    def setup_logging(self):
        Path("logs").mkdir(exist_ok=True)
        level = logging.DEBUG if self.config["general"].get("debug") else logging.INFO
        logging.basicConfig(
            level=level,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            handlers=[
                logging.FileHandler("logs/phantomphish.log"),
                logging.StreamHandler(),
            ],
        )
        self.logger = logging.getLogger("PhantomPhish")

    # ------------------------------------------------------------------ #
    # Retention cleanup
    # ------------------------------------------------------------------ #
    def start_cleanup_scheduler(self):
        if not self.config["security"].get("auto_cleanup", True):
            return
        if not self._acquire_cleanup_lock():
            # Another process (e.g. a sibling gunicorn worker) already owns the
            # purge loop, so this one stays out of its way.
            self.logger.info("Cleanup scheduler already running elsewhere; skipping")
            return
        thread = threading.Thread(
            target=self._cleanup_loop, daemon=True, name="CleanupScheduler"
        )
        thread.start()
        self.logger.info("Automatic retention cleanup scheduler started")

    def _acquire_cleanup_lock(self):
        """Best-effort single-flight lock so only ONE process runs the purge
        loop, even under multiple gunicorn workers. The fd is held for the life
        of the process. On platforms without fcntl (Windows dev server, which is
        single-process anyway) we just proceed."""
        try:
            Path("outputs").mkdir(exist_ok=True)
            self._cleanup_lock_fd = open("outputs/.cleanup.lock", "w")
            try:
                import fcntl
            except ImportError:
                return True
            try:
                fcntl.flock(self._cleanup_lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True
            except OSError:
                self._cleanup_lock_fd.close()
                self._cleanup_lock_fd = None
                return False
        except Exception:  # noqa: BLE001 - never let locking crash startup
            return True

    def _cleanup_loop(self):
        while True:
            time.sleep(3600)
            try:
                cleaned = self.security.cleanup_old_data(self.campaigns.db_path)
                if cleaned:
                    self.logger.debug("Cleaned %d old records", cleaned)
            except Exception as e:  # noqa: BLE001
                self.logger.error("Cleanup loop error: %s", e)

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def list_templates(self):
        return self.templates.get_available_templates()

    def start_server(self, port=None, host=None):
        port = port or self.config["general"].get("default_port", 8080)
        host = host or self.config["general"].get("bind_host", "127.0.0.1")
        self.start_cleanup_scheduler()
        server = PhantomServer(
            port=port, host=host, config=self.config, campaign_manager=self.campaigns
        )
        server.run()


def _deep_merge(base, override):
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result
