from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from studio.publish.redact import install, redact


def load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def days_left() -> float | None:
    raw = os.environ.get("INSTAGRAM_TOKEN_EXPIRES_AT", "").strip()
    if not raw:
        return None
    exp = datetime.fromisoformat(raw)
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    return (exp - datetime.now(timezone.utc)).total_seconds() / 86400


def token_check() -> int:
    install()
    left = days_left()
    if left is None:
        print("token expiry unknown")
        return 0
    print(f"token days left: {left:.1f}")
    return 0 if left > 0 else 1


def write_env(path: Path, updates: dict[str, str]) -> None:
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line and not line.strip().startswith("#") else ""
        if key in updates:
            out.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            out.append(line)
    for key, value in updates.items():
        if key not in seen:
            out.append(f"{key}={value}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    for key, value in updates.items():
        os.environ[key] = value


def apply_refresh(env_path: Path, payload: dict) -> None:
    install()
    token = str(payload.get("access_token") or "")
    if not token:
        raise RuntimeError("token refresh returned no access_token")
    seconds = int(payload.get("expires_in") or 0)
    expires = datetime.now(timezone.utc) + timedelta(seconds=seconds)
    write_env(env_path, {
        "INSTAGRAM_ACCESS_TOKEN": token,
        "INSTAGRAM_TOKEN_EXPIRES_AT": expires.isoformat(timespec="seconds"),
    })
    print(f"token refreshed, days left: {seconds / 86400:.1f}")
    if token in os.environ.get("INSTAGRAM_ACCESS_TOKEN", ""):
        return
    raise RuntimeError(redact("token refresh failed to store"))
