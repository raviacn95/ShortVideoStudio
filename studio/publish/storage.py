from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Protocol

from adapters.storage_mock import MockStorage
from adapters.storage_s3 import S3Storage
from studio.publish.tokens import load_env_file


class Storage(Protocol):
    keys: list[str]

    def put(self, path: Path) -> str: ...

    def delete_all(self) -> None: ...


class StorageHolder:
    current: MockStorage | None = None

    def reset(self) -> None:
        self.current = None


holder = StorageHolder()


def _pick(limits: dict[str, Any], name: str, env_key: str, default: str = "") -> str:
    env = os.environ.get(env_key, "").strip()
    if env:
        return env
    block = limits.get("storage") or {}
    return str(block.get(name) or default).strip()


def open_storage(limits: dict[str, Any], env_path: Path | None = None) -> Storage:
    if env_path is not None:
        load_env_file(env_path)
    if os.environ.get("STUDIO_STORAGE") == "mock" or os.environ.get("STUDIO_PUBLISH_ADAPTER") == "mock":
        store = MockStorage()
        holder.current = store
        return store
    block = limits.get("storage") or {}
    return S3Storage(
        endpoint=_pick(limits, "endpoint", "S3_ENDPOINT"),
        bucket=_pick(limits, "bucket", "S3_BUCKET"),
        region=_pick(limits, "region", "S3_REGION", "auto"),
        access_key=os.environ.get("S3_ACCESS_KEY_ID", "").strip(),
        secret_key=os.environ.get("S3_SECRET_ACCESS_KEY", "").strip(),
        expires=int(block.get("presign_seconds") or 7200),
    )
