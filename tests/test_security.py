import time

import pytest

from core.security import AuthorizationError, SecurityManager


def test_encryption_round_trip(config):
    sm = SecurityManager(config)
    token = sm.encrypt_data("user@example.com")
    assert token != b"user@example.com"
    assert sm.decrypt_data(token) == "user@example.com"


def test_hash_secret_is_deterministic_and_hides_plaintext(config):
    sm = SecurityManager(config)
    h1 = sm.hash_secret("Sup3rSecret!")
    h2 = sm.hash_secret("Sup3rSecret!")
    assert h1 == h2                      # deterministic -> duplicates correlate
    assert "Sup3rSecret!" not in h1      # plaintext never present
    assert sm.hash_secret("other") != h1


def test_authorization_gate_blocks_without_acknowledgement(config, monkeypatch):
    monkeypatch.delenv("PHANTOMPHISH_AUTHORIZED", raising=False)
    sm = SecurityManager(config)
    with pytest.raises(AuthorizationError):
        sm.require_authorization()


def test_authorization_gate_passes_with_env(config, monkeypatch):
    monkeypatch.setenv("PHANTOMPHISH_AUTHORIZED", "1")
    sm = SecurityManager(config)
    assert sm.require_authorization() is True


def test_authorization_gate_passes_with_config(config):
    config["security"]["authorization_acknowledged"] = True
    sm = SecurityManager(config)
    assert sm.require_authorization() is True


def test_domain_authorization(config, tmp_path):
    sm = SecurityManager(config)
    domains = tmp_path / "domains.json"
    future = time.time() + 3600
    past = time.time() - 3600
    domains.write_text(
        '{"good.com": {"expires": %d}, "old.com": {"expires": %d}}' % (future, past)
    )
    assert sm.is_domain_authorized("localhost")            # loopback always ok
    assert sm.is_domain_authorized("good.com", str(domains))
    assert not sm.is_domain_authorized("old.com", str(domains))   # expired
    assert not sm.is_domain_authorized("evil.com", str(domains))  # not listed
