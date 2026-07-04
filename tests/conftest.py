import os
import sys

import pytest
from cryptography.fernet import Fernet

# Ensure the project root is importable when running `pytest` from anywhere.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture
def config():
    """A self-contained config that never touches disk (key + salt pre-set)."""
    return {
        "general": {"debug": False, "data_retention_hours": 24, "default_port": 8080},
        "simulation": {"training_redirect": "/training"},
        "security": {
            "auto_cleanup": True,
            "authorization_acknowledged": False,
            "encryption_key": Fernet.generate_key().decode(),
            "hash_salt": "unit-test-salt",
        },
    }
