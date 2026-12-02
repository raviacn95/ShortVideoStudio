from __future__ import annotations

import secrets
from pathlib import Path

from studio.publish.redact import track


class MockStorage:
    def __init__(self) -> None:
        self.keys: list[str] = []
        self.urls: list[str] = []
        self.deleted = False

    def put(self, path: Path) -> str:
        key = secrets.token_urlsafe(32)
        self.keys.append(key)
        url = f"https://private.invalid/object/{key}?X-Amz-Signature=SECRETURL"
        self.urls.append(url)
        track(url)
        return url

    def delete_all(self) -> None:
        self.keys.clear()
        self.deleted = True
