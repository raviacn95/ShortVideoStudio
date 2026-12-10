from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _no_saved_keys(monkeypatch):
    """Tests never see the user's saved image keys, so none of them calls a real image service."""
    for name in ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "POLLINATIONS_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("studio.userenv.get", lambda name: "")
