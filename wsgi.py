"""WSGI entry point for running PhantomPhish behind a production web server.

The Flask dev server (`python phantom.py serve`) is fine for local testing, but
for an actual engagement you should front the app with a real WSGI server and a
reverse proxy that terminates TLS. Example:

    export PHANTOMPHISH_AUTHORIZED=1
    gunicorn --bind 127.0.0.1:8080 wsgi:application

The authorization gate is enforced here at import time, so serving the app via
gunicorn/uWSGI cannot bypass it — a worker will refuse to boot unless the
exercise has been acknowledged as authorized.
"""

from core.engine import PhantomEngine
from core.server import PhantomServer

_engine = PhantomEngine()
# Hard gate: raises AuthorizationError (worker fails to start) if not authorized.
_engine.security.require_authorization()

# Start retention cleanup here (it is no longer started on engine construction).
# A single-flight lock means only one gunicorn worker actually runs the loop.
_engine.start_cleanup_scheduler()

_server = PhantomServer(config=_engine.config, campaign_manager=_engine.campaigns)

# The WSGI callable gunicorn/uWSGI import ("wsgi:application").
application = _server.app
