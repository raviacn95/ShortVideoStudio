from __future__ import annotations

import logging
import os

_installed = False
_extra: list[str] = []


def track(secret: str) -> None:
    if secret and secret not in _extra:
        _extra.append(secret)


def secrets() -> list[str]:
    found: list[str] = []
    for key in ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_APP_SECRET", "S3_SECRET_ACCESS_KEY",
                "FACEBOOK_APP_SECRET", "FACEBOOK_USER_TOKEN",
                "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        value = os.environ.get(key, "")
        if len(value) >= 8:
            found.append(value)
    found.extend(_extra)
    return found


def redact(text: str) -> str:
    for secret in secrets():
        text = text.replace(secret, "[redacted]")
    return text


class RedactFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(str(record.msg))
        if isinstance(record.args, dict):
            record.args = {k: redact(v) if isinstance(v, str) else v for k, v in record.args.items()}
        elif isinstance(record.args, tuple):
            record.args = tuple(redact(v) if isinstance(v, str) else v for v in record.args)
        for key, value in list(record.__dict__.items()):
            if isinstance(value, str):
                cleaned = redact(value)
                if cleaned != value:
                    setattr(record, key, cleaned)
        return True


def install() -> None:
    global _installed
    root = logging.getLogger("studio")
    if not any(isinstance(item, RedactFilter) for item in root.filters):
        root.addFilter(RedactFilter())
    for handler in root.handlers:
        if not any(isinstance(item, RedactFilter) for item in handler.filters):
            handler.addFilter(RedactFilter())
    _installed = True
