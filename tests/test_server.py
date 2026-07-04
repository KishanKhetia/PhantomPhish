import json

import pytest

from campaign_manager import CampaignManager
from core.security import SecurityManager
from core.server import PhantomServer


@pytest.fixture
def client(config, tmp_path):
    sm = SecurityManager(config)
    cm = CampaignManager(db_path=str(tmp_path / "srv.db"), security_manager=sm)
    server = PhantomServer(config=config, campaign_manager=cm)
    server.app.config["TESTING"] = True
    cid = cm.create_campaign("Srv Test", "email/Gmail")
    rid = cm.add_recipient(cid, "target@corp.com")
    return server.app.test_client(), cm, cid, rid


def test_template_served_with_tracking_injected(client):
    c, cm, cid, rid = client
    resp = c.get(f"/email/Gmail?c={cid}&r={rid}")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    # Placeholder tokens must be replaced, not left raw.
    assert "__PHANTOM_ACTION__" not in body
    assert f"/submit?c={cid}&r={rid}" in body
    assert "px.gif" in body
    assert "authorized security-awareness simulation" in body.lower()
    # Serving the page records a click.
    assert any(e["event_type"] == "click" for e in cm.events_for_campaign(cid))


def test_pixel_records_open(client):
    c, cm, cid, rid = client
    resp = c.get(f"/px.gif?c={cid}&r={rid}")
    assert resp.status_code == 200
    assert resp.mimetype == "image/gif"
    assert any(e["event_type"] == "open" for e in cm.events_for_campaign(cid))


def test_submit_records_event_without_storing_password(client):
    c, cm, cid, rid = client
    resp = c.post(
        f"/submit?c={cid}&r={rid}",
        data={"username": "target@corp.com", "password": "Hunter2Password"},
    )
    # Redirects to the training/debrief page.
    assert resp.status_code == 302
    assert "/training" in resp.headers["Location"]

    events = [e for e in cm.events_for_campaign(cid) if e["event_type"] == "submit"]
    assert len(events) == 1
    detail = json.loads(events[0]["detail"])
    assert detail["password_submitted"] is True
    assert detail["password_length"] == len("Hunter2Password")
    # The plaintext password must NOT appear anywhere in the stored record.
    assert "Hunter2Password" not in json.dumps(events[0])


def test_simulation_header_present(client):
    c, cm, cid, rid = client
    resp = c.get(f"/email/Gmail?c={cid}&r={rid}")
    assert resp.headers.get("X-PhantomPhish-Simulation") == "authorized-awareness-training"


def test_training_page_served(client):
    c, cm, cid, rid = client
    resp = c.get("/training")
    assert resp.status_code == 200
    assert "phishing test" in resp.get_data(as_text=True).lower()


def test_unknown_template_404(client):
    c, cm, cid, rid = client
    assert c.get("/email/DoesNotExist").status_code == 404
