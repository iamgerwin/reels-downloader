import json
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def no_proxy_settings(monkeypatch):
    """Keep the computer's own proxy settings out of the tests."""
    for name in ("http_proxy", "https_proxy", "all_proxy", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)


@pytest.fixture
def load_formats():
    """Real format lists captured from both sites, without media links."""

    def load(name):
        return json.loads((Path(__file__).parent / "fixtures" / f"{name}.json").read_text())

    return load
