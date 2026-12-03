from campaign_manager import CampaignManager
from core.reporting import ReportBuilder
from core.security import SecurityManager


def _cm(config, tmp_path):
    sm = SecurityManager(config)
    return CampaignManager(db_path=str(tmp_path / "test.db"), security_manager=sm), sm


def test_campaign_and_recipient_lifecycle(config, tmp_path):
    cm, _ = _cm(config, tmp_path)
    cid = cm.create_campaign("Q3 Test", "email/Gmail")
    assert cm.get_campaign(cid)["name"] == "Q3 Test"

    created = cm.add_recipients_bulk(cid, ["a@corp.com", ("b@corp.com", "Bob")])
    assert len(created) == 2
    recipients = cm.list_recipients(cid)
    emails = {r["email"] for r in recipients}
    assert emails == {"a@corp.com", "b@corp.com"}


def test_recipient_email_encrypted_at_rest(config, tmp_path):
    cm, _ = _cm(config, tmp_path)
    cid = cm.create_campaign("Enc", "email/Gmail")
    rid = cm.add_recipient(cid, "secret@corp.com")
    # Raw row must not contain the plaintext email.
    conn = cm._connect()
    row = conn.execute("SELECT email_enc, email_plain FROM recipients WHERE rid=?", (rid,)).fetchone()
    conn.close()
    assert row["email_plain"] is None
    assert b"secret@corp.com" not in bytes(row["email_enc"])
    # But it decrypts back correctly through the manager.
    assert cm.get_recipient(rid)["email"] == "secret@corp.com"


def test_generate_link_contains_tracking_params(config, tmp_path):
    cm, _ = _cm(config, tmp_path)
    cid = cm.create_campaign("Links", "email/Outlook")
    rid = cm.add_recipient(cid, "x@corp.com")
    link = cm.generate_link("phish.example.com", cid, rid)
    assert "email/Outlook" in link
    assert f"c={cid}" in link and f"r={rid}" in link


def test_report_metrics(config, tmp_path):
    cm, _ = _cm(config, tmp_path)
    cid = cm.create_campaign("Metrics", "email/Gmail")
    r1 = cm.add_recipient(cid, "one@corp.com")
    r2 = cm.add_recipient(cid, "two@corp.com")
    cm.record_event(cid, r1, "open")
    cm.record_event(cid, r1, "click")
    cm.record_event(cid, r1, "submit", detail={"password_length": 8})
    cm.record_event(cid, r2, "open")

    report = ReportBuilder(cm).build(cid)
    t = report["totals"]
    assert t["recipients"] == 2
    assert t["opened"] == 2
    assert t["clicked"] == 1
    assert t["submitted"] == 1
    assert t["submit_rate"] == 50.0


def test_csv_report_includes_named_attribution(config, tmp_path):
    cm, _ = _cm(config, tmp_path)
    cid = cm.create_campaign("Attribution", "email/Gmail")
    rid = cm.add_recipient(cid, "victim@corp.com", name="Vic Tim")
    cm.record_event(cid, rid, "click")
    cm.record_event(cid, rid, "submit", ip="10.0.0.9", user_agent="UA/1.0",
                    detail={"password_length": 7})

    import csv as _csv
    csv_out = ReportBuilder(cm).render_csv(cid)
    reader = list(_csv.reader(csv_out.strip().splitlines()))
    header = reader[0]
    assert header[:5] == ["name", "email", "opened", "clicked", "submitted"]
    row = [r for r in reader[1:] if "victim@corp.com" in r][0]
    assert "Vic Tim" in row          # the named person
    assert "10.0.0.9" in row         # source IP for the client report
    # The password column exists but is EMPTY when capture is off (the default).
    assert header[-1] == "password"
    assert row[header.index("password")] == ""


def test_captured_password_is_encrypted_at_rest_and_decrypts_in_report(config, tmp_path):
    cm, sm = _cm(config, tmp_path)
    cid = cm.create_campaign("Capture", "email/Gmail")
    rid = cm.add_recipient(cid, "victim@corp.com", name="Vic Tim")
    # Simulate what the server writes when capture_credentials is ON:
    detail = {"password_length": 7, "password_enc": sm.encrypt_data("hunter2").decode()}
    cm.record_event(cid, rid, "submit", ip="10.0.0.9", detail=detail)

    # On disk the plaintext never appears.
    conn = cm._connect()
    raw = conn.execute("SELECT detail FROM events WHERE rid=?", (rid,)).fetchone()["detail"]
    conn.close()
    assert "hunter2" not in raw

    # But the report decrypts it for the operator.
    report = ReportBuilder(cm).build(cid)
    entry = report["recipients"][rid]
    assert entry["password"] == "hunter2"
    assert report["totals"]["credentials_captured"] == 1
