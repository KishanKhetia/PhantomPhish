from core.engine import _deep_merge
from core.template_manager import TemplateManager


def test_deep_merge_preserves_defaults():
    base = {"a": {"x": 1, "y": 2}, "b": 3}
    override = {"a": {"y": 20}, "c": 4}
    merged = _deep_merge(base, override)
    assert merged == {"a": {"x": 1, "y": 20}, "b": 3, "c": 4}


def test_template_discovery_finds_generated_templates():
    tm = TemplateManager()
    templates = tm.get_available_templates()
    assert "email/Gmail" in templates
    assert "enterprise/office365" in templates
    # Internal pages (underscore-prefixed) are not offered as lures.
    assert not any(t.split("/")[-1].startswith("_") for t in templates)
    assert "_training" not in [t.split("/")[-1] for t in templates]


def test_render_replaces_tokens():
    tm = TemplateManager()
    html = tm.render("email/Gmail", action_url="/submit?c=1&r=2", tracker_html="<pixel>")
    assert html is not None
    assert "__PHANTOM_ACTION__" not in html
    assert "__PHANTOM_TRACKER__" not in html
    assert "/submit?c=1&r=2" in html
    assert "<pixel>" in html
    assert "authorized security-awareness simulation" in html.lower()


def test_render_missing_template_returns_none():
    tm = TemplateManager()
    assert tm.render("email/Nope") is None
