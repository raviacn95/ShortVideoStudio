"""Free FLUX.1 [schnell] stills from Cloudflare Workers AI (10,000 free neurons a day, no card).

Needs CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN (a token with Workers AI permission),
in the environment or saved with setx. One 1024x1024 image costs ~58 neurons (~170 a day).
The model only makes squares, so the still is cut to the centre 9:16 band (576x1024).
When the day's free allocation is used up, `Exhausted` is raised once and the caller moves on
to the next free source for the rest of the run.
"""
from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from studio import userenv

MODEL = "@cf/black-forest-labs/flux-1-schnell"
API = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/" + MODEL
STEPS = 4                 # FLUX schnell is tuned for 4 steps; each extra step costs 9.6 neurons
TIMEOUT_S = 60
PORTRAIT = 9 / 16
QUOTA_WORDS = ("allocation", "neurons", "quota", "4006")
_exhausted = False


class Exhausted(RuntimeError):
    """The account's free daily allocation is used up (resets 00:00 UTC)."""


def credentials() -> tuple[str, str]:
    return userenv.get("CLOUDFLARE_ACCOUNT_ID"), userenv.get("CLOUDFLARE_API_TOKEN")


def available() -> bool:
    account, token = credentials()
    return bool(account and token) and not _exhausted


def portrait_crop(blob: bytes, dest: Path) -> None:
    """Decode the square image and keep the centre 9:16 band."""
    import cv2
    import numpy as np

    image = cv2.imdecode(np.frombuffer(blob, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError("cloudflare: undecodable image")
    h, w = image.shape[:2]
    cw = min(w, int(round(h * PORTRAIT)))
    x0 = (w - cw) // 2
    dest.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dest), image[:, x0:x0 + cw], [cv2.IMWRITE_JPEG_QUALITY, 93])


def fetch_still(prompt: str, dest: Path, attempts: int = 4) -> None:
    global _exhausted
    account, token = credentials()
    body = json.dumps({"prompt": prompt[:2048], "steps": STEPS}).encode()
    last = "cloudflare: no attempt"
    for attempt in range(attempts):
        req = urllib.request.Request(API.format(account=account), data=body, method="POST")
        req.add_header("Authorization", f"Bearer {token}")
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            image = (payload.get("result") or {}).get("image")
            if not payload.get("success", True) or not image:
                raise RuntimeError(f"cloudflare: {payload.get('errors')}")
            portrait_crop(base64.b64decode(image), dest)
            return
        except urllib.error.HTTPError as exc:
            text = exc.read().decode("utf-8", errors="replace").lower()
            last = f"cloudflare: HTTP {exc.code}"
            if any(word in text for word in QUOTA_WORDS) or exc.code in {401, 403}:
                _exhausted = True  # quota spent or token refused: stop asking for this run
                raise Exhausted(last) from exc
            if exc.code not in {429, 500, 502, 503, 504}:
                raise RuntimeError(last) from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            last = f"cloudflare: {exc}"
        time.sleep(2 ** (attempt + 1))  # 2, 4, 8 s: rides out a busy moment without dropping to the slow tier
    raise RuntimeError(last)
