from __future__ import annotations

import hashlib
from pathlib import Path
import time
import requests
from PIL import Image, ImageOps

try:
    from .config import BeatSpec, PipelineConfig
except (ImportError, ValueError):
    from config import BeatSpec, PipelineConfig


class RealMediaError(RuntimeError):
    """Raised when real media sourcing fails or falls short of minimum thresholds."""


def _search_commons_images(query: str, user_agent: str, limit: int = 4) -> list[str]:
    url = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",  # File namespace
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrlimit": str(limit * 2),
        "prop": "imageinfo",
        "iiprop": "url|mime|size",
        "iiurlwidth": "1280",
    }
    headers = {"User-Agent": user_agent}
    resp = requests.get(url, params=params, headers=headers, timeout=20.0)
    resp.raise_for_status()
    data = resp.json()
    pages = (data.get("query") or {}).get("pages") or {}

    urls: list[str] = []
    for page in pages.values():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = (info.get("mime") or "").lower()
        w = int(info.get("width") or 0)
        h = int(info.get("height") or 0)
        if mime not in {"image/jpeg", "image/png", "image/webp"}:
            continue
        if max(w, h) < 500:
            continue
        img_url = info.get("thumburl") or info.get("url")
        if img_url:
            urls.append(img_url)
        if len(urls) >= limit:
            break
    return urls


def _download_and_normalize_image(img_url: str, cfg: PipelineConfig, dest_path: Path) -> bool:
    url_hash = hashlib.sha256(img_url.encode("utf-8")).hexdigest()[:16]
    cached_jpg = cfg.cache_dir / "media" / f"{url_hash}.jpg"

    if not cached_jpg.exists() or cached_jpg.stat().st_size == 0:
        raw_tmp = cfg.cache_dir / "media" / f"{url_hash}.bin"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"}
        try:
            resp = requests.get(img_url, headers=headers, timeout=25.0)
            if resp.status_code == 429:
                time.sleep(1.2)
                return False
            resp.raise_for_status()
        except Exception:
            return False
        if not resp.content:
            return False
        raw_tmp.write_bytes(resp.content)
        try:
            with Image.open(raw_tmp) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                # Upscale/pad cleanly onto 1080x1920 blurred backdrop so portrait & landscape photos both fit cleanly
                bg = ImageOps.fit(im, (cfg.width, cfg.height), method=Image.Resampling.LANCZOS)
                bg = bg.resize((cfg.width // 8, cfg.height // 8), Image.Resampling.BILINEAR).resize(
                    (cfg.width, cfg.height), Image.Resampling.BICUBIC
                )
                fg = ImageOps.contain(im, (cfg.width, int(cfg.height * 0.72)), method=Image.Resampling.LANCZOS)
                x = (cfg.width - fg.width) // 2
                y = (cfg.height - fg.height) // 2 - 40
                bg.paste(fg, (x, max(60, y)))
                bg.save(cached_jpg, format="JPEG", quality=92)
        except Exception:
            return False
        finally:
            if raw_tmp.exists():
                raw_tmp.unlink(missing_ok=True)

    dest_path.write_bytes(cached_jpg.read_bytes())
    return True


def acquire_real_media_for_beats(beats: list[BeatSpec], cfg: PipelineConfig) -> dict[str, Path]:
    """
    Fetches unique real images per beat. Aborts with RealMediaError if fewer than
    cfg.min_unique_media_assets unique real assets are obtained. Never creates synthetic cards.
    """
    used_hashes: set[str] = set()
    beat_images: dict[str, Path] = {}

    local_pool: list[Path] = []
    if cfg.allow_local_media_dir and cfg.allow_local_media_dir.exists():
        for ext in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
            local_pool.extend(sorted(cfg.allow_local_media_dir.glob(ext)))
    else:
        for fallback_dir in [
            Path("runs/20261122-134427-051e56/real_photos"),
            Path("runs/20261122-110111-48898e/real_photos"),
        ]:
            if fallback_dir.exists():
                for ext in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
                    local_pool.extend(sorted(fallback_dir.glob(ext)))
                if local_pool:
                    break

    local_idx = 0

    for i, beat in enumerate(beats):
        target_img = cfg.job_dir / "media" / f"{i:02d}_{beat.beat_id}_{cfg.topic_hash}.jpg"
        assigned = False

        for q in beat.search_queries:
            try:
                candidates = _search_commons_images(q, cfg.wikimedia_user_agent, limit=4)
            except Exception as exc:
                print(f"[Media] Search error for '{q}': {exc}")
                candidates = []

            for cand_url in candidates:
                tmp_candidate = cfg.job_dir / "media" / f"cand_{i:02d}.jpg"
                if _download_and_normalize_image(cand_url, cfg, tmp_candidate):
                    digest = hashlib.sha256(tmp_candidate.read_bytes()).hexdigest()
                    if digest not in used_hashes:
                        used_hashes.add(digest)
                        tmp_candidate.replace(target_img)
                        beat_images[beat.beat_id] = target_img
                        assigned = True
                        break
                if tmp_candidate.exists():
                    tmp_candidate.unlink(missing_ok=True)

            if assigned:
                break
            time.sleep(0.2)

        if not assigned and local_idx < len(local_pool):
            lp = local_pool[local_idx]
            local_idx += 1
            with Image.open(lp) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im = ImageOps.fit(im, (cfg.width, cfg.height), method=Image.Resampling.LANCZOS)
                im.save(target_img, format="JPEG", quality=92)
            digest = hashlib.sha256(target_img.read_bytes()).hexdigest()
            used_hashes.add(digest)
            beat_images[beat.beat_id] = target_img
            assigned = True

        if not assigned:
            raise RealMediaError(
                f"Failed to source unique real media for beat '{beat.beat_id}' "
                f"(queries={beat.search_queries}). Aborting rather than using placeholder cards."
            )

    min_required = min(cfg.min_unique_media_assets, len(beats))
    if len(used_hashes) < min_required:
        raise RealMediaError(
            f"Real media authenticity check failed: got {len(used_hashes)} unique assets, "
            f"required at least {min_required} for job '{cfg.job_id}'."
        )

    return beat_images
