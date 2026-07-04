"""PhantomPhish delivery server.

Serves lure templates and records three signals per recipient:

* open   - the tracking pixel loaded (email opened / page rendered)
* click  - the lure link was followed and the page served
* submit - the form was submitted

On submit the visitor is sent to an educational training page. The server
never stores a submitted password; it keeps only a salted hash and the length,
which is all an awareness programme needs to measure risk.
"""

import base64
import logging
from pathlib import Path

from flask import Flask, Response, redirect, request

from campaign_manager import CampaignManager
from core.security import SecurityManager
from core.template_manager import TemplateManager

# A 1x1 transparent GIF used as the open-tracking pixel.
_PIXEL = base64.b64decode(
    "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
)


class PhantomServer:
    def __init__(self, port=8080, host="127.0.0.1", config=None, campaign_manager=None):
        self.app = Flask(__name__)
        self.port = port
        self.host = host
        self.config = config or {}
        self.logger = logging.getLogger("PhantomPhish.Server")
        self.security = SecurityManager(self.config)
        self.campaigns = campaign_manager or CampaignManager(security_manager=self.security)
        self.templates = TemplateManager()
        self.training_url = self.config.get("simulation", {}).get(
            "training_redirect", "/training"
        )
        self._setup_routes()

    # ------------------------------------------------------------------ #
    # Request helpers
    # ------------------------------------------------------------------ #
    def _context(self):
        return request.args.get("c", ""), request.args.get("r", "")

    def _tracker_html(self, campaign_id, rid):
        return (
            f'<img src="/px.gif?c={campaign_id}&r={rid}" width="1" height="1" '
            f'alt="" style="position:absolute;left:-9999px;" aria-hidden="true">'
        )

    def _stamp(self, response):
        # Make the simulation unambiguous to any defender inspecting traffic.
        response.headers["X-PhantomPhish-Simulation"] = "authorized-awareness-training"
        return response

    # ------------------------------------------------------------------ #
    # Routes
    # ------------------------------------------------------------------ #
    def _setup_routes(self):
        app = self.app

        @app.after_request
        def _add_marker(resp):  # noqa: ANN001
            return self._stamp(resp)

        @app.route("/px.gif")
        def pixel():
            campaign_id, rid = self._context()
            if campaign_id and rid:
                self.campaigns.record_event(
                    campaign_id, rid, "open",
                    ip=request.remote_addr,
                    user_agent=request.headers.get("User-Agent", ""),
                )
            return Response(_PIXEL, mimetype="image/gif")

        @app.route("/submit", methods=["POST"])
        def submit():
            campaign_id = request.args.get("c", request.form.get("c", "unknown"))
            rid = request.args.get("r", request.form.get("r", "unknown"))
            username = request.form.get("username", request.form.get("email", ""))
            password = request.form.get("password", "")

            detail = {
                "username_submitted": bool(username),
                "username_enc": (
                    self.security.encrypt_data(username).decode() if username else None
                ),
                "password_submitted": bool(password),
                "password_length": len(password),
                # Salted hash only - the plaintext password is discarded here.
                "password_fingerprint": self.security.hash_secret(password),
            }
            self.campaigns.record_event(
                campaign_id, rid, "submit",
                ip=request.remote_addr,
                user_agent=request.headers.get("User-Agent", ""),
                detail=detail,
            )
            self.logger.info(
                "Submit recorded for campaign=%s recipient=%s (password NOT stored)",
                campaign_id, rid,
            )
            return redirect(f"{self.training_url}?c={campaign_id}&r={rid}")

        @app.route("/training")
        def training():
            html = self.templates.render("_training", action_url="#", tracker_html="")
            if html is None:
                return "Training page not found", 404
            return html

        @app.route("/")
        def index():
            # Only expose the template index on loopback to avoid tipping off
            # recipients who guess the root URL.
            if request.remote_addr not in {"127.0.0.1", "::1"}:
                return redirect(self.training_url)
            links = "".join(
                f'<li><a href="/{t}">/{t}</a></li>'
                for t in self.templates.get_available_templates()
            )
            return (
                "<h2>PhantomPhish - local template index (loopback only)</h2>"
                f"<ul>{links}</ul>"
            )

        @app.route("/<path:template_path>")
        def serve_template(template_path):
            campaign_id, rid = self._context()
            html = self.templates.render(
                template_path,
                action_url=f"/submit?c={campaign_id}&r={rid}",
                tracker_html=self._tracker_html(campaign_id, rid),
            )
            if html is None:
                return "Page not found", 404
            if campaign_id and rid:
                self.campaigns.record_event(
                    campaign_id, rid, "click",
                    ip=request.remote_addr,
                    user_agent=request.headers.get("User-Agent", ""),
                )
            return html

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #
    def run(self):
        # Hard authorization gate - refuses to start without acknowledgement.
        self.security.require_authorization()

        print(f"\n  PhantomPhish server starting on http://{self.host}:{self.port}")
        print("  AUTHORIZED SIMULATION USE ONLY\n")
        print("  Available templates:")
        for t in self.templates.get_available_templates():
            print(f"    - http://{self.host}:{self.port}/{t}")
        print(f"\n  Training/debrief page: http://{self.host}:{self.port}/training\n")

        Path("outputs").mkdir(exist_ok=True)
        self.app.run(host=self.host, port=self.port, debug=False)
