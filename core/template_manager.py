"""Template discovery and rendering.

Templates are plain, self-contained HTML files stored under
``templates/<category>/<Name>/index.html``. Each lure page contains two literal
placeholder tokens that the server fills in per request:

* ``__PHANTOM_ACTION__``   - the form's POST target (carries campaign + recipient)
* ``__PHANTOM_TRACKER__``  - an invisible open-tracking pixel plus a source
  comment that unambiguously marks the page as an authorized simulation.

We use literal token replacement (not Jinja) on purpose: template bodies are
attacker-realistic HTML/CSS/JS and must never be evaluated as a template
language.
"""

from pathlib import Path

CATEGORIES = ["social_media", "email", "enterprise", "mobile"]

ACTION_TOKEN = "__PHANTOM_ACTION__"
TRACKER_TOKEN = "__PHANTOM_TRACKER__"

SIMULATION_MARKER = (
    "<!-- PHANTOMPHISH: authorized security-awareness simulation. "
    "This page is not affiliated with the impersonated brand. -->"
)


class TemplateManager:
    def __init__(self, templates_root="templates"):
        self.root = Path(templates_root)

    # ------------------------------------------------------------------ #
    # Discovery
    # ------------------------------------------------------------------ #
    def get_available_templates(self):
        """Flat list like ['email/Gmail', 'enterprise/office365', ...]."""
        found = []
        for category in CATEGORIES:
            cat_path = self.root / category
            if not cat_path.exists():
                continue
            for tdir in sorted(cat_path.iterdir()):
                if tdir.name.startswith("_"):
                    continue  # internal pages (e.g. _training) are not lures
                if tdir.is_dir() and (tdir / "index.html").exists():
                    if (tdir / "index.html").stat().st_size > 0:
                        found.append(f"{category}/{tdir.name}")
        return found

    def get_templates_by_category(self):
        grouped = {}
        for category in CATEGORIES:
            cat_path = self.root / category
            grouped[category] = []
            if not cat_path.exists():
                continue
            for tdir in sorted(cat_path.iterdir()):
                if tdir.name.startswith("_"):
                    continue
                if tdir.is_dir() and (tdir / "index.html").exists():
                    if (tdir / "index.html").stat().st_size > 0:
                        grouped[category].append(tdir.name)
        return grouped

    def template_exists(self, template_path):
        return self._resolve(template_path) is not None

    # ------------------------------------------------------------------ #
    # Rendering
    # ------------------------------------------------------------------ #
    def _resolve(self, template_path):
        template_path = template_path.strip("/")
        index_file = self.root / template_path / "index.html"
        if index_file.exists() and index_file.stat().st_size > 0:
            return index_file
        return None

    def render(self, template_path, action_url="#", tracker_html=""):
        """Return the template HTML with simulation tokens substituted."""
        index_file = self._resolve(template_path)
        if index_file is None:
            return None
        html = index_file.read_text(encoding="utf-8")
        html = html.replace(ACTION_TOKEN, action_url)
        html = html.replace(TRACKER_TOKEN, tracker_html + SIMULATION_MARKER)
        # Defensive: if a template forgot the marker token, still stamp it.
        if SIMULATION_MARKER not in html:
            html = html.replace("</body>", tracker_html + SIMULATION_MARKER + "</body>", 1)
        return html
