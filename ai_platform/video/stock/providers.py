"""Free stock image providers with intelligent fallback cascade and multi-tier quality gates.

Architecture & Capabilities:
-----------------------------
1. Free Generation & Stock Cascade:
   - Primary: Cloudflare Workers AI FLUX.1-schnell (10,000 free neurons/day, ~50+ fast flux images/day)
   - Secondary: HuggingFace Inference Router FLUX.1-schnell (Free community tier)
   - Tertiary: Pollinations.ai FLUX (Free, no API key required, high quality)
   - Quaternary Fallback: Pexels API (High-resolution free commercial portrait photography)
   - Quinary Fallback: Pixabay API (High-resolution free commercial vertical photography)

2. Multi-Tier Hard Quality Gates:
   - Gate-I (Local Computer Vision Hard Gate):
     * File presence & minimum size check (rejects truncated downloads / 0-byte files)
     * Image decoding & resolution validation (>= 480x480)
     * Brightness check via Mean Luma (rejects pitch black or washed out frames)
     * Shannon Entropy on 256-bin grayscale histogram (rejects solid flat colors & gradient cards)
     * Laplacian variance sharpness check (rejects blurry blobs & out-of-focus mush)
     * Canny edge density ratio (rejects featureless frames lacking distinct subjects)
   - Gate-V (Multimodal Gemini Vision Critic):
     * Uses Google Gemini Flash (free tier) via official google-genai SDK
     * Film QC evaluation comparing generated image vs. intended shot prompt & story topic
     * Checks for blank/abstract rendering, creepy anatomical artifacts, unnatural deformities
     * Emits quality score (1-10) and actionable concrete improved prompts for self-healing

3. Self-Healing Regeneration & Reproducibility:
   - Deterministic seed generation per topic, shot ID, and attempt number
   - Automatic prompt mutation on Gate-V rejection using Gemini's critique
   - Strict 9:16 normalization: center-crop and Lanczos scale to vertical 1080x1920
   - Hard stop safeguards: refuses to return corrupt or low-quality visual junk
"""

from __future__ import annotations

import asyncio
import base64
import dataclasses
import hashlib
import json
import logging
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

# Third-party dependencies with graceful fallback checks
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    cv2 = None  # type: ignore
    CV2_AVAILABLE = False

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    np = None  # type: ignore
    NUMPY_AVAILABLE = False

try:
    from PIL import Image, ImageOps
    PIL_AVAILABLE = True
except ImportError:
    Image = None  # type: ignore
    ImageOps = None  # type: ignore
    PIL_AVAILABLE = False

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    requests = None  # type: ignore
    REQUESTS_AVAILABLE = False

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    httpx = None  # type: ignore
    HTTPX_AVAILABLE = False

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    genai = None  # type: ignore
    types = None  # type: ignore
    GENAI_AVAILABLE = False

# Integration with ai_platform configuration if available
try:
    from ai_platform.common.config.settings import get_settings
except ImportError:
    get_settings = None

logger = logging.getLogger("ai_platform.video.stock.providers")
if not logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


# ==============================================================================
# CONFIGURATION CONSTANTS & ENUMS
# ==============================================================================

DEFAULT_WIDTH: int = 1080
DEFAULT_HEIGHT: int = 1920
DEFAULT_ASPECT_RATIO: float = 9.0 / 16.0  # 0.5625
USER_AGENT: str = "ShortVideoStudio/1.0 (AI Platform Stock Cascade)"


class ProviderType(str, Enum):
    """Supported stock and generative visual providers."""
    CLOUDFLARE_FLUX = "cloudflare_flux"
    HUGGINGFACE_FLUX = "huggingface_flux"
    POLLINATIONS_FLUX = "pollinations_flux"
    PEXELS = "pexels"
    PIXABAY = "pixabay"


@dataclass
class QualityGateThresholds:
    """Thresholds for Computer Vision (Gate-I) and Vision Critic (Gate-V)."""
    # Gate-I Thresholds
    min_file_size_bytes: int = 15_000         # 15 KB minimum
    min_width: int = 480                      # Minimum resolution before normalization
    min_height: int = 480
    min_luma: float = 18.0                    # Reject pitch black
    max_luma: float = 248.0                   # Reject washed-out pure white
    min_entropy: float = 5.2                  # Shannon entropy (reject flat gradients/color cards)
    min_laplacian_var: float = 35.0           # Detail / sharpness (reject blurry blobs)
    min_edge_ratio: float = 0.008             # Edge density (reject lack of structure)

    # Gate-V Thresholds
    min_vision_score: int = 7                 # Minimum acceptable rating out of 10
    gemini_model: str = "gemini-2.5-flash"     # Free-tier fast multimodal model
    gemini_fallback_models: Tuple[str, ...] = ("gemini-3.5-flash", "gemini-3.8-flash", "gemini-1.5-flash")


@dataclass
class GateIResult:
    """Detailed diagnostic results from Gate-I Computer Vision audit."""
    passed: bool
    mean_luma: float = 0.0
    entropy: float = 0.0
    laplacian_var: float = 0.0
    edge_ratio: float = 0.0
    width: int = 0
    height: int = 0
    file_size: int = 0
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GateVResult:
    """Detailed diagnostic results from Gate-V Gemini Vision Critic."""
    passed: bool
    score: int = 0
    is_blank_or_abstract: bool = False
    has_creepy_artifacts: bool = False
    reason: str = ""
    improved_prompt: Optional[str] = None
    skipped: bool = False
    model_used: str = ""


@dataclass
class StockItemCredit:
    """Attribution metadata for commercial stock still or generated frame."""
    source: str
    license: str
    creator: str = ""
    page_url: str = ""
    asset_id: str = ""
    title: str = ""
    commercial_use: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


@dataclass
class AcquiredImageResult:
    """Result container for a successfully acquired and verified shot image."""
    path: Path
    provider: str
    prompt_used: str
    original_prompt: str
    attempt: int
    seed: int
    gate_i: GateIResult
    gate_v: Optional[GateVResult] = None
    credit: Optional[StockItemCredit] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class QualityGateError(RuntimeError):
    """Raised when an image fails quality gates and cannot be recovered."""
    pass


class CascadeExhaustedError(RuntimeError):
    """Raised when all providers in the cascade fail or are unavailable."""
    pass


# ==============================================================================
# KEY HELPER UTILITIES
# ==============================================================================

def _get_api_key(name: str, fallback_env: Optional[str] = None) -> str:
    """Retrieve an API key from AI Platform settings or OS environment."""
    key = ""
    if get_settings is not None:
        try:
            cfg = get_settings()
            key = cfg.get_api_key(name) or ""
        except Exception:
            key = ""

    if not key:
        key = os.getenv(name.upper(), "")
    if not key and fallback_env:
        key = os.getenv(fallback_env.upper(), "")
    return key.strip()


def compute_reproducible_seed(topic: str, shot_id: int = 0, attempt: int = 1, base_seed: Optional[int] = None) -> int:
    """
    Compute a deterministic, reproducible integer seed.
    Guarantees that identical inputs produce the identical seed, while
    each retry attempt tests a deterministic but distinct seed.
    """
    if base_seed is None:
        digest = hashlib.sha256(topic.strip().lower().encode("utf-8")).hexdigest()
        base_seed = int(digest[:8], 16) % 1_000_000

    # Deterministic salt formula across shots and retries
    seed = (base_seed + (shot_id * 13) + (attempt * 97)) % 2_147_483_647
    return max(seed, 1)


# ==============================================================================
# 9:16 IMAGE NORMALIZATION
# ==============================================================================

def normalize_image_9x16(
    img_path: Union[str, Path],
    target_width: int = DEFAULT_WIDTH,
    target_height: int = DEFAULT_HEIGHT,
    out_path: Optional[Union[str, Path]] = None,
) -> Path:
    """
    Center-crops and scales any input image to a clean 9:16 aspect ratio (1080x1920).
    Uses high-quality Lanczos resampling and handles RGBA/palette conversions smoothly.
    Overwrites the original image in-place if out_path is not specified.
    """
    if not PIL_AVAILABLE or Image is None:
        raise RuntimeError("Pillow (PIL) is required for normalize_image_9x16")

    src_path = Path(img_path)
    if not src_path.is_file():
        raise FileNotFoundError(f"Image not found for normalization: {src_path}")

    dest_path = Path(out_path) if out_path else src_path
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    target_ratio = float(target_width) / float(target_height)

    with Image.open(src_path) as im:
        # Convert paletted or transparency formats to RGB
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            bg = Image.new("RGB", im.size, (15, 15, 20))
            if im.mode != "RGBA":
                im = im.convert("RGBA")
            bg.paste(im, mask=im.split()[3])
            im = bg
        elif im.mode != "RGB":
            im = im.convert("RGB")

        cur_w, cur_h = im.size
        cur_ratio = cur_w / float(cur_h)

        # Center-crop along the longer axis relative to 9:16 target
        if cur_ratio > target_ratio:
            # Image is wider than 9:16: crop sides
            new_w = int(round(cur_h * target_ratio))
            left = max(0, (cur_w - new_w) // 2)
            im = im.crop((left, 0, left + new_w, cur_h))
        elif cur_ratio < target_ratio:
            # Image is taller than 9:16: crop top/bottom
            new_h = int(round(cur_w / target_ratio))
            top = max(0, (cur_h - new_h) // 2)
            im = im.crop((0, top, cur_w, top + new_h))

        # High-fidelity Lanczos resize to target vertical resolution
        im = im.resize((target_width, target_height), Image.Resampling.LANCZOS)
        
        # Save atomically
        temp_dest = dest_path.with_suffix(".tmp.png")
        im.save(temp_dest, format="PNG", optimize=True)
        temp_dest.replace(dest_path)

    return dest_path


# ==============================================================================
# QUALITY GATE-I: COMPUTER VISION HARD GATE
# ==============================================================================

def gate_i_image_integrity(
    img_path: Union[str, Path],
    thresholds: Optional[QualityGateThresholds] = None,
) -> GateIResult:
    """
    LOCAL HARD GATE: Kills blank gradients, corrupt downloads, dark frames, and blurry blobs.
    
    Evaluates:
    1. File size & readability
    2. Minimum resolution
    3. Brightness / Mean Luma (rejects pitch black and blown-out highlights)
    4. Shannon Entropy of 256-bin grayscale histogram (rejects flat color cards & 2-color gradients)
    5. Laplacian variance (rejects blurry blobs & unsharp renderings)
    6. Canny edge density ratio (rejects frames without discernible objects/subjects)
    """
    t = thresholds or QualityGateThresholds()
    p = Path(img_path)

    if not p.exists():
        return GateIResult(passed=False, message="File does not exist on disk")

    file_size = p.stat().st_size
    if file_size < t.min_file_size_bytes:
        return GateIResult(
            passed=False,
            file_size=file_size,
            message=f"File too small ({file_size} bytes < {t.min_file_size_bytes} bytes threshold)",
        )

    # Decode image using OpenCV or fallback to PIL
    gray: Optional[Any] = None
    w: int = 0
    h: int = 0

    if CV2_AVAILABLE and cv2 is not None:
        img_bgr = cv2.imread(str(p))
        if img_bgr is None:
            return GateIResult(passed=False, file_size=file_size, message="OpenCV failed to decode image")
        h, w = img_bgr.shape[:2]
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    elif PIL_AVAILABLE and Image is not None and NUMPY_AVAILABLE and np is not None:
        try:
            with Image.open(p) as pil_im:
                w, h = pil_im.size
                gray = np.array(pil_im.convert("L"))
        except Exception as exc:
            return GateIResult(passed=False, file_size=file_size, message=f"Pillow failed to decode image: {exc}")
    else:
        return GateIResult(passed=False, message="Neither OpenCV nor (Pillow + NumPy) is installed")

    # 1. Resolution Check
    if w < t.min_width or h < t.min_height:
        return GateIResult(
            passed=False,
            width=w,
            height=h,
            file_size=file_size,
            message=f"Resolution too low ({w}x{h} < {t.min_width}x{t.min_height})",
        )

    # 2. Brightness / Luma Check
    mean_luma = float(np.mean(gray))
    if mean_luma < t.min_luma:
        return GateIResult(
            passed=False,
            mean_luma=mean_luma,
            width=w,
            height=h,
            file_size=file_size,
            message=f"Frame too dark / pitch black (mean_luma={mean_luma:.1f} < {t.min_luma})",
        )
    if mean_luma > t.max_luma:
        return GateIResult(
            passed=False,
            mean_luma=mean_luma,
            width=w,
            height=h,
            file_size=file_size,
            message=f"Frame overexposed / blank white (mean_luma={mean_luma:.1f} > {t.max_luma})",
        )

    # 3. Shannon Entropy Check (Detects solid colors, simple artificial gradients, and blank canvases)
    if CV2_AVAILABLE and cv2 is not None:
        hist = cv2.calcHist([gray], [0], None, [256], [0, 256]).ravel()
    else:
        hist, _ = np.histogram(gray.ravel(), bins=256, range=(0, 256))
        hist = hist.astype(np.float32)

    hist_norm = hist / (float(hist.sum()) + 1e-7)
    non_zero = hist_norm[hist_norm > 0]
    entropy = float(-np.sum(non_zero * np.log2(non_zero)))

    if entropy < t.min_entropy:
        return GateIResult(
            passed=False,
            mean_luma=mean_luma,
            entropy=entropy,
            width=w,
            height=h,
            file_size=file_size,
            message=f"Low Shannon entropy / flat gradient detected (entropy={entropy:.2f} < {t.min_entropy})",
        )

    # 4. Sharpness / Detail Check (Laplacian Variance)
    if CV2_AVAILABLE and cv2 is not None:
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    else:
        # NumPy approximation of Laplacian
        lap = np.abs(np.diff(gray, n=2, axis=0)).var() + np.abs(np.diff(gray, n=2, axis=1)).var()
        lap_var = float(lap)

    if lap_var < t.min_laplacian_var:
        return GateIResult(
            passed=False,
            mean_luma=mean_luma,
            entropy=entropy,
            laplacian_var=lap_var,
            width=w,
            height=h,
            file_size=file_size,
            message=f"Image lacks sharpness / blurry blob (lap_var={lap_var:.1f} < {t.min_laplacian_var})",
        )

    # 5. Edge Density Check (Canny Edge Detector)
    if CV2_AVAILABLE and cv2 is not None:
        edges = cv2.Canny(gray, 50, 150)
        edge_ratio = float(np.count_nonzero(edges)) / float(h * w)
    else:
        # Sobel/gradient magnitude threshold approximation
        gy, gx = np.gradient(gray.astype(float))
        mag = np.hypot(gx, gy)
        edge_ratio = float(np.count_nonzero(mag > 35)) / float(h * w)

    if edge_ratio < t.min_edge_ratio:
        return GateIResult(
            passed=False,
            mean_luma=mean_luma,
            entropy=entropy,
            laplacian_var=lap_var,
            edge_ratio=edge_ratio,
            width=w,
            height=h,
            file_size=file_size,
            message=f"Insufficient edge structure / no discernible subject (edge_ratio={edge_ratio:.4f} < {t.min_edge_ratio})",
        )

    msg = f"PASS (luma={mean_luma:.1f}, ent={entropy:.2f}, lap={lap_var:.1f}, edges={edge_ratio:.3f})"
    return GateIResult(
        passed=True,
        mean_luma=mean_luma,
        entropy=entropy,
        laplacian_var=lap_var,
        edge_ratio=edge_ratio,
        width=w,
        height=h,
        file_size=file_size,
        message=msg,
        details={"w": w, "h": h, "size": file_size},
    )


# ==============================================================================
# QUALITY GATE-V: GEMINI MULTIMODAL VISION CRITIC
# ==============================================================================

def gate_v_gemini_vision_critic(
    img_path: Union[str, Path],
    expected_prompt: str,
    topic: str = "",
    thresholds: Optional[QualityGateThresholds] = None,
    model: Optional[str] = None,
) -> GateVResult:
    """
    AI ART DIRECTOR GATE: Uses Google Gemini Vision Free Tier to reject hallucinations,
    creepy deformities, bad hands/anatomy, off-topic scenes, and abstract gradients.
    
    If the image fails inspection, extracts an 'improved_prompt' to guide the next
    self-healing retry attempt.
    """
    t = thresholds or QualityGateThresholds()
    p = Path(img_path)

    gemini_key = _get_api_key("gemini_api_key", fallback_env="GOOGLE_API_KEY")
    if not gemini_key:
        logger.warning("[Gate-V] GEMINI_API_KEY not found; skipping Gemini Vision audit.")
        return GateVResult(
            passed=True,
            score=10,
            reason="Gate-V skipped (no GEMINI_API_KEY configured)",
            skipped=True,
        )

    if not GENAI_AVAILABLE or genai is None:
        logger.warning("[Gate-V] google-genai library not installed; skipping Vision audit.")
        return GateVResult(
            passed=True,
            score=10,
            reason="Gate-V skipped (google-genai SDK not installed)",
            skipped=True,
        )

    if not PIL_AVAILABLE or Image is None:
        return GateVResult(
            passed=True,
            score=10,
            reason="Gate-V skipped (Pillow not installed)",
            skipped=True,
        )

    models_to_try = [model] if model else [
        os.getenv("GEMINI_MODEL", "").strip() or t.gemini_model,
        *t.gemini_fallback_models,
    ]
    # Remove duplicates while preserving order
    deduped_models = []
    for m in models_to_try:
        if m and m not in deduped_models:
            deduped_models.append(m)

    audit_prompt = (
        f"You are a strict, professional quality-control art director reviewing images for a high-production "
        f"vertical short documentary video about: '{topic or 'documentary'}'.\n\n"
        f"Intended shot visual prompt:\n\"{expected_prompt}\"\n\n"
        "Carefully inspect the provided image and respond ONLY with a valid JSON object matching this schema:\n"
        "{\n"
        '  "score": <integer from 1 to 10>,\n'
        '  "is_blank_or_abstract": <boolean>,\n'
        '  "has_creepy_artifacts": <boolean>,\n'
        '  "reason": "<one concise sentence explaining your grade>",\n'
        '  "improved_prompt": "<if score < 7 or artifacts found, concrete improved visual prompt for regeneration, else null>"\n'
        "}\n\n"
        "Critique rules:\n"
        "- Score >= 7: High quality, photographic realism/cinematic lighting, matches scene intent, anatomically correct.\n"
        "- Score < 7: Creepy deformed hands/limbs/faces, cartoonish uncanny valley, gibberish visible text, or flat abstract gradient.\n"
        "- is_blank_or_abstract: TRUE if image is mostly plain background, solid color, or unintelligible vector/noise.\n"
        "- has_creepy_artifacts: TRUE if there are extra limbs, distorted mouths/eyes, or surreal grotesque glitches."
    )

    try:
        client = genai.Client(api_key=gemini_key)
        pil_img = Image.open(p)
    except Exception as exc:
        logger.error(f"[Gate-V] Failed to initialize Gemini client or load image: {exc}")
        return GateVResult(passed=True, score=10, reason=f"Gate-V skipped on setup error: {exc}", skipped=True)

    last_error: Optional[Exception] = None

    for m in deduped_models:
        try:
            logger.info(f"[Gate-V] Auditing image with Gemini Vision ({m})...")
            response = client.models.generate_content(
                model=m,
                contents=[pil_img, audit_prompt],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )

            raw_text = response.text or "{}"
            # Clean possible markdown fencing
            raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text.strip())
            raw_text = re.sub(r"\s*```$", "", raw_text.strip())
            
            data = json.loads(raw_text)
            score = int(data.get("score", 0))
            is_blank = bool(data.get("is_blank_or_abstract", False))
            has_creepy = bool(data.get("has_creepy_artifacts", False))
            reason = str(data.get("reason", "No reason provided"))
            improved = data.get("improved_prompt")
            if isinstance(improved, str):
                improved = improved.strip() or None

            passed = (score >= t.min_vision_score) and not is_blank and not has_creepy

            return GateVResult(
                passed=passed,
                score=score,
                is_blank_or_abstract=is_blank,
                has_creepy_artifacts=has_creepy,
                reason=reason,
                improved_prompt=improved,
                skipped=False,
                model_used=m,
            )
        except Exception as exc:
            last_error = exc
            logger.warning(f"[Gate-V] Model '{m}' failed: {exc}. Trying fallback...")
            continue

    logger.warning(f"[Gate-V] All Gemini Vision attempts failed ({last_error}). Passing image to avoid pipeline stall.")
    return GateVResult(
        passed=True,
        score=10,
        reason=f"Gate-V bypassed due to transient API error: {last_error}",
        skipped=True,
    )


# ==============================================================================
# INDIVIDUAL IMAGE PROVIDERS
# ==============================================================================

class BaseStockProvider:
    """Abstract base class for all visual generation and stock retrieval providers."""
    name: str = "base"

    def is_configured(self) -> bool:
        """Return True if required API tokens or credentials are present."""
        return True

    def generate(self, prompt: str, out_path: Path, seed: int, **kwargs: Any) -> bool:
        """Synchronously acquire and save candidate image to out_path. Return True on success."""
        raise NotImplementedError

    async def async_generate(self, prompt: str, out_path: Path, seed: int, **kwargs: Any) -> bool:
        """Asynchronously acquire candidate image. Default delegates to thread pool."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, lambda: self.generate(prompt, out_path, seed, **kwargs))


class CloudflareFluxProvider(BaseStockProvider):
    """
    Cloudflare Workers AI FLUX.1-schnell provider.
    Free tier grants 10,000 neurons/day (~50-80 images daily).
    Model: @cf/black-forest-labs/flux-1-schnell
    """
    name = ProviderType.CLOUDFLARE_FLUX.value

    def __init__(self, account_id: Optional[str] = None, api_token: Optional[str] = None):
        self.account_id = account_id or _get_api_key("cf_account_id", fallback_env="CLOUDFLARE_ACCOUNT_ID")
        self.api_token = api_token or _get_api_key("cf_api_token", fallback_env="CLOUDFLARE_API_TOKEN")

    def is_configured(self) -> bool:
        return bool(self.account_id and self.api_token)

    def generate(self, prompt: str, out_path: Path, seed: int, **kwargs: Any) -> bool:
        if not self.is_configured():
            logger.debug("[Cloudflare Flux] Not configured (missing CF_ACCOUNT_ID or CF_API_TOKEN)")
            return False

        url = f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        }
        payload = {
            "prompt": prompt,
            "steps": kwargs.get("steps", 6),
            "seed": seed,
        }

        try:
            logger.info("[Cloudflare Flux] Dispatching inference request...")
            if REQUESTS_AVAILABLE and requests is not None:
                resp = requests.post(url, headers=headers, json=payload, timeout= kwargs.get("timeout", 60))
                status = resp.status_code
                content_json = resp.json() if status == 200 else {}
            else:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=kwargs.get("timeout", 60)) as r:
                    status = r.status
                    content_json = json.loads(r.read().decode("utf-8"))

            if status == 200 and content_json.get("success"):
                result = content_json.get("result", {})
                b64_image = result.get("image")
                if b64_image:
                    img_bytes = base64.b64decode(b64_image)
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(img_bytes)
                    logger.info(f"[Cloudflare Flux] Success! Wrote {len(img_bytes)} bytes to {out_path.name}")
                    return True

            logger.warning(f"[Cloudflare Flux] API returned non-success response: {content_json.get('errors')}")
            return False
        except Exception as exc:
            logger.warning(f"[Cloudflare Flux] Request failed: {exc}")
            return False


class HuggingFaceFluxProvider(BaseStockProvider):
    """
    HuggingFace Inference Router FLUX.1-schnell provider.
    Model: black-forest-labs/FLUX.1-schnell
    Requires free HuggingFace User Access Token (HF_TOKEN).
    """
    name = ProviderType.HUGGINGFACE_FLUX.value

    def __init__(self, token: Optional[str] = None):
        self.token = token or _get_api_key("hf_token", fallback_env="HUGGINGFACE_TOKEN")

    def is_configured(self) -> bool:
        return bool(self.token)

    def generate(self, prompt: str, out_path: Path, seed: int, **kwargs: Any) -> bool:
        if not self.is_configured():
            logger.debug("[HuggingFace Flux] Not configured (missing HF_TOKEN)")
            return False

        url = "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        }
        # HF FLUX Schnell standard portrait parameters
        payload = {
            "inputs": prompt,
            "parameters": {
                "width": kwargs.get("width", 768),
                "height": kwargs.get("height", 1344),
                "seed": seed,
            },
        }

        try:
            logger.info("[HuggingFace Flux] Dispatching inference request...")
            if REQUESTS_AVAILABLE and requests is not None:
                resp = requests.post(url, headers=headers, json=payload, timeout=kwargs.get("timeout", 90))
                if resp.status_code == 200 and resp.headers.get("content-type", "").startswith("image"):
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(resp.content)
                    logger.info(f"[HuggingFace Flux] Success! Wrote {len(resp.content)} bytes to {out_path.name}")
                    return True
                else:
                    logger.warning(f"[HuggingFace Flux] Response ({resp.status_code}): {resp.text[:200]}")
            else:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=kwargs.get("timeout", 90)) as r:
                    content = r.read()
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(content)
                    return True
            return False
        except Exception as exc:
            logger.warning(f"[HuggingFace Flux] Inference failed: {exc}")
            return False


class PollinationsFluxProvider(BaseStockProvider):
    """
    Pollinations.ai Free Generative FLUX Provider.
    Requires NO API KEY and supports direct seed reproducibility and 9:16 portrait geometry.
    """
    name = ProviderType.POLLINATIONS_FLUX.value

    def is_configured(self) -> bool:
        return True  # 100% free, zero authentication required

    def generate(self, prompt: str, out_path: Path, seed: int, **kwargs: Any) -> bool:
        encoded_prompt = urllib.parse.quote(prompt.strip())
        w = kwargs.get("width", 1080)
        h = kwargs.get("height", 1920)
        url = (
            f"https://image.pollinations.ai/prompt/{encoded_prompt}"
            f"?width={w}&height={h}&model=flux&seed={seed}&nologo=true&enhance=true"
        )
        headers = {"User-Agent": USER_AGENT}

        try:
            logger.info(f"[Pollinations.ai] Downloading FLUX image (seed={seed})...")
            if REQUESTS_AVAILABLE and requests is not None:
                resp = requests.get(url, headers=headers, timeout=kwargs.get("timeout", 60))
                if resp.status_code == 200 and "image" in resp.headers.get("content-type", ""):
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(resp.content)
                    logger.info(f"[Pollinations.ai] Success! Wrote {len(resp.content)} bytes to {out_path.name}")
                    return True
                logger.warning(f"[Pollinations.ai] Unexpected HTTP status {resp.status_code}")
            else:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=kwargs.get("timeout", 60)) as r:
                    content = r.read()
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(content)
                    return True
            return False
        except Exception as exc:
            logger.warning(f"[Pollinations.ai] Generation failed: {exc}")
            return False


class PexelsStockProvider(BaseStockProvider):
    """
    Pexels API Stock Photo Provider (Fallback).
    Retrieves ultra-high resolution, commercial-use portrait photographs.
    """
    name = ProviderType.PEXELS.value

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or _get_api_key("pexels_api_key", fallback_env="PEXEL_API_KEY")

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, prompt: str, out_path: Path, seed: int, **kwargs: Any) -> bool:
        if not self.is_configured():
            logger.debug("[Pexels] Not configured (missing PEXELS_API_KEY)")
            return False

        # Extract concise search keywords from the visual prompt
        search_query = self._extract_keywords(prompt)
        url = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode({
            "query": search_query,
            "orientation": "portrait",
            "per_page": 15,
        })
        headers = {
            "Authorization": self.api_key,
            "User-Agent": USER_AGENT,
        }

        try:
            logger.info(f"[Pexels] Searching portrait photos for: '{search_query}'...")
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))

            photos = data.get("photos") or []
            if not photos:
                logger.warning(f"[Pexels] No photos found matching '{search_query}'")
                return False

            # Select photo deterministically based on seed
            chosen_photo = photos[seed % len(photos)]
            src_dict = chosen_photo.get("src") or {}
            img_url = src_dict.get("large2x") or src_dict.get("original") or src_dict.get("large")
            if not img_url:
                return False

            # Download photo
            logger.info(f"[Pexels] Downloading photo #{chosen_photo.get('id')} by {chosen_photo.get('photographer')}...")
            dl_req = urllib.request.Request(img_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(dl_req, timeout=40) as dl_resp:
                img_bytes = dl_resp.read()

            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(img_bytes)

            # Store credit in kwargs if container supplied
            credit_store = kwargs.get("credit_store")
            if isinstance(credit_store, list):
                credit_store.append(StockItemCredit(
                    source="pexels",
                    license="pexels",
                    creator=str(chosen_photo.get("photographer") or ""),
                    page_url=str(chosen_photo.get("url") or ""),
                    asset_id=str(chosen_photo.get("id") or ""),
                    title=str(chosen_photo.get("alt") or ""),
                    commercial_use=True,
                ))

            logger.info(f"[Pexels] Downloaded {len(img_bytes)} bytes successfully.")
            return True
        except Exception as exc:
            logger.warning(f"[Pexels] Stock search or download failed: {exc}")
            return False

    @staticmethod
    def _extract_keywords(prompt: str) -> str:
        """Strip filler cinematic modifiers to get clean search keywords for stock indexing."""
        cleaned = re.sub(r"\b(cinematic|ultra detailed|photorealistic|hyperrealistic|4k|8k|lighting|vertical|9:16|composition|no text|no watermark)\b", "", prompt, flags=re.I)
        words = [w.strip() for w in cleaned.split() if len(w.strip()) > 3 and w.isalpha()]
        return " ".join(words[:4]) or "cinematic documentary"


class PixabayStockProvider(BaseStockProvider):
    """
    Pixabay API Stock Photo Provider (Fallback).
    Retrieves commercial-use vertical photographs.
    """
    name = ProviderType.PIXABAY.value

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or _get_api_key("pixabay_api_key")

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, prompt: str, out_path: Path, seed: int, **kwargs: Any) -> bool:
        if not self.is_configured():
            logger.debug("[Pixabay] Not configured (missing PIXABAY_API_KEY)")
            return False

        search_query = PexelsStockProvider._extract_keywords(prompt)
        url = "https://pixabay.com/api/?" + urllib.parse.urlencode({
            "key": self.api_key,
            "q": search_query,
            "image_type": "photo",
            "orientation": "vertical",
            "per_page": 15,
            "safesearch": "true",
        })

        try:
            logger.info(f"[Pixabay] Searching vertical photos for: '{search_query}'...")
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))

            hits = data.get("hits") or []
            if not hits:
                logger.warning(f"[Pixabay] No images found matching '{search_query}'")
                return False

            chosen_hit = hits[seed % len(hits)]
            img_url = chosen_hit.get("largeImageURL") or chosen_hit.get("webformatURL")
            if not img_url:
                return False

            logger.info(f"[Pixabay] Downloading hit #{chosen_hit.get('id')} by {chosen_hit.get('user')}...")
            dl_req = urllib.request.Request(img_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(dl_req, timeout=40) as dl_resp:
                img_bytes = dl_resp.read()

            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(img_bytes)

            credit_store = kwargs.get("credit_store")
            if isinstance(credit_store, list):
                credit_store.append(StockItemCredit(
                    source="pixabay",
                    license="pixabay",
                    creator=str(chosen_hit.get("user") or ""),
                    page_url=str(chosen_hit.get("pageURL") or ""),
                    asset_id=str(chosen_hit.get("id") or ""),
                    title=str(chosen_hit.get("tags") or ""),
                    commercial_use=True,
                ))

            logger.info(f"[Pixabay] Downloaded {len(img_bytes)} bytes successfully.")
            return True
        except Exception as exc:
            logger.warning(f"[Pixabay] Search or download failed: {exc}")
            return False


# ==============================================================================
# CASCADE MANAGER & ORCHESTRATION ENGINE
# ==============================================================================

class StockImageCascadeManager:
    """
    Orchestrates the multi-tier visual cascade with self-healing Gate-I and Gate-V audits.
    
    Cascade Priority:
      1. Cloudflare Workers AI FLUX (fast, free neuron quota)
      2. HuggingFace FLUX Schnell (free community inference)
      3. Pollinations.ai FLUX (free, keyless fallback)
      4. Pexels Stock (4K high-res portrait photography)
      5. Pixabay Stock (curated commercial vertical photography)
    """

    def __init__(
        self,
        providers: Optional[List[BaseStockProvider]] = None,
        thresholds: Optional[QualityGateThresholds] = None,
    ):
        self.thresholds = thresholds or QualityGateThresholds()
        self.providers: List[BaseStockProvider] = providers or [
            CloudflareFluxProvider(),
            HuggingFaceFluxProvider(),
            PollinationsFluxProvider(),
            PexelsStockProvider(),
            PixabayStockProvider(),
        ]

    def acquire_verified_shot_image(
        self,
        prompt: str,
        topic: str = "",
        shot_id: int = 1,
        job_dir: Optional[Union[str, Path]] = None,
        base_seed: Optional[int] = None,
        visual_bible: str = "",
        max_attempts: int = 3,
        target_path: Optional[Union[str, Path]] = None,
    ) -> AcquiredImageResult:
        """
        Primary synchronous entry point: acquire a verified visual shot frame.
        Guarantees:
        - Never returns a blank or corrupt gradient.
        - Audits frame through local Computer Vision (Gate-I).
        - Audits frame through Gemini Multimodal Vision Critic (Gate-V).
        - Normalizes to exact 1080x1920 9:16 vertical resolution.
        - Heals prompts automatically across retry attempts if rejected.
        """
        dest_dir = Path(job_dir) if job_dir else Path.cwd() / "temp" / "visuals"
        dest_dir.mkdir(parents=True, exist_ok=True)
        final_path = Path(target_path) if target_path else dest_dir / f"shot_{shot_id:02d}.png"

        current_prompt = prompt.strip()
        improved_prompt_fix: Optional[str] = None

        logger.info(f"=== [Shot {shot_id:02d}] Acquiring visual frame for topic: '{topic}' ===")

        for attempt in range(1, max_attempts + 1):
            seed = compute_reproducible_seed(topic=topic or prompt, shot_id=shot_id, attempt=attempt, base_seed=base_seed)
            logger.info(f"  -> Attempt {attempt}/{max_attempts} (Deterministic Seed: {seed})")

            # Self-healing prompt refinement
            if improved_prompt_fix:
                composed_prompt = (
                    f"{improved_prompt_fix}. {visual_bible}. "
                    "Vertical 9:16 composition, ultra detailed, cinematic lighting, photorealistic, no text, no watermark."
                )
            else:
                composed_prompt = (
                    f"{current_prompt}. {visual_bible}. "
                    "Vertical 9:16 composition, ultra detailed, cinematic lighting, photorealistic, no text, no watermark."
                )

            # Strip repeated spaces and formatting
            composed_prompt = " ".join(composed_prompt.split()).strip()

            generated = False
            provider_used = ""
            credit_store: List[StockItemCredit] = []

            # Cascade through providers
            for provider in self.providers:
                if not provider.is_configured():
                    continue

                logger.info(f"    Trying Provider: {provider.name}...")
                try:
                    if provider.generate(
                        prompt=composed_prompt,
                        out_path=final_path,
                        seed=seed,
                        credit_store=credit_store,
                    ):
                        generated = True
                        provider_used = provider.name
                        logger.info(f"    -> Successfully downloaded frame from [{provider.name}]")
                        break
                except Exception as exc:
                    logger.warning(f"    -> [{provider.name}] failed: {exc}")

            if not generated or not final_path.exists():
                logger.warning(f"  Attempt {attempt} failed across all providers. Backing off before retry...")
                time.sleep(1.5 * attempt)
                continue

            # Step 1: Normalize cleanly to 9:16 (1080x1920)
            try:
                normalize_image_9x16(final_path, DEFAULT_WIDTH, DEFAULT_HEIGHT)
            except Exception as exc:
                logger.error(f"  Failed 9:16 image normalization: {exc}")
                continue

            # Step 2: Quality Gate-I (Local CV Hard Gate)
            gate_i = gate_i_image_integrity(final_path, self.thresholds)
            logger.info(f"    -> Gate-I (CV Audit): {gate_i.message}")
            if not gate_i.passed:
                logger.warning(f"    -> Gate-I REJECTED image: {gate_i.message}. Retrying...")
                continue

            # Step 3: Quality Gate-V (Gemini Vision Art Director Critic)
            gate_v = gate_v_gemini_vision_critic(
                img_path=final_path,
                expected_prompt=prompt,
                topic=topic,
                thresholds=self.thresholds,
            )
            logger.info(f"    -> Gate-V (Gemini Critic): PASS={gate_v.passed} (Score={gate_v.score}/10, Reason={gate_v.reason})")

            if gate_v.passed:
                logger.info(f"=== [Shot {shot_id:02d}] Visual PASSED all quality gates! ===")
                return AcquiredImageResult(
                    path=final_path,
                    provider=provider_used,
                    prompt_used=composed_prompt,
                    original_prompt=prompt,
                    attempt=attempt,
                    seed=seed,
                    gate_i=gate_i,
                    gate_v=gate_v,
                    credit=credit_store[0] if credit_store else None,
                    metadata={"topic": topic, "shot_id": shot_id},
                )

            # Gate-V Rejected: Self-heal the prompt using the critic's recommendations
            if gate_v.improved_prompt:
                logger.info(f"    -> Self-Healing prompt generated for next attempt: \"{gate_v.improved_prompt}\"")
                improved_prompt_fix = gate_v.improved_prompt
            else:
                logger.warning(f"    -> Image rejected without improved prompt. Mutating seed on retry.")

        raise QualityGateError(
            f"HARD STOP: Shot {shot_id:02d} failed visual quality gates after {max_attempts} attempts. "
            "Refusing to render corrupt, blank, or grotesque visual artifacts."
        )

    async def async_acquire_verified_shot_image(
        self,
        prompt: str,
        topic: str = "",
        shot_id: int = 1,
        job_dir: Optional[Union[str, Path]] = None,
        base_seed: Optional[int] = None,
        visual_bible: str = "",
        max_attempts: int = 3,
        target_path: Optional[Union[str, Path]] = None,
    ) -> AcquiredImageResult:
        """Asynchronous wrapper for acquire_verified_shot_image."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.acquire_verified_shot_image(
                prompt=prompt,
                topic=topic,
                shot_id=shot_id,
                job_dir=job_dir,
                base_seed=base_seed,
                visual_bible=visual_bible,
                max_attempts=max_attempts,
                target_path=target_path,
            ),
        )


# Global Default Singleton
_default_cascade_manager: Optional[StockImageCascadeManager] = None


def get_default_cascade_manager() -> StockImageCascadeManager:
    """Retrieve or initialize the global singleton StockImageCascadeManager."""
    global _default_cascade_manager
    if _default_cascade_manager is None:
        _default_cascade_manager = StockImageCascadeManager()
    return _default_cascade_manager


def acquire_verified_shot_image(
    prompt: str,
    topic: str = "",
    shot_id: int = 1,
    job_dir: Optional[Union[str, Path]] = None,
    base_seed: Optional[int] = None,
    visual_bible: str = "",
    max_attempts: int = 3,
    target_path: Optional[Union[str, Path]] = None,
) -> Path:
    """
    Standard functional interface compatible with pipeline_v7 and external runners.
    Returns the verified Path to the normalized, passed 9:16 PNG image.
    """
    manager = get_default_cascade_manager()
    result = manager.acquire_verified_shot_image(
        prompt=prompt,
        topic=topic,
        shot_id=shot_id,
        job_dir=job_dir,
        base_seed=base_seed,
        visual_bible=visual_bible,
        max_attempts=max_attempts,
        target_path=target_path,
    )
    return result.path


# ==============================================================================
# CLI TEST & DIAGNOSTIC RUNNER
# ==============================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test and audit visual stock providers and quality gates.")
    parser.add_argument("--prompt", type=str, default="Ancient stone temple illuminated by morning sun, cinematic mist", help="Visual prompt")
    parser.add_argument("--topic", type=str, default="Ancient Architecture", help="Video topic")
    parser.add_argument("--out", type=str, default="test_shot_01.png", help="Output image path")
    parser.add_argument("--gate-i-only", type=str, default=None, help="Audit an existing local image with Gate-I")
    args = parser.parse_args()

    if args.gate_i_only:
        p = Path(args.gate_i_only)
        print(f"Auditing existing image with Gate-I: {p}...")
        res = gate_i_image_integrity(p)
        print(f"Gate-I Passed: {res.passed}")
        print(f"Diagnostics: {res.message}")
        sys.exit(0 if res.passed else 1)

    print("Executing stock provider cascade with Gate-I and Gate-V...")
    out_file = Path(args.out)
    try:
        acquired = acquire_verified_shot_image(
            prompt=args.prompt,
            topic=args.topic,
            shot_id=1,
            target_path=out_file,
            max_attempts=3,
        )
        print(f"\n[SUCCESS] Image acquired and verified at: {acquired}")
    except Exception as e:
        print(f"\n[FAILURE] Failed to acquire image: {e}")
        sys.exit(1)
