"""
hero_extractor_birefnet.py — BiRefNet High-Res Cutout + Edge Refinement Engine
===============================================================================
Replaces basic rembg u2net with BiRefNet (birefnet-general) when available,
followed by halo color decontamination and guided alpha edge feathering.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[2]


class BiRefNetHeroExtractor:
    def __init__(self):
        self._session = None
        self._model_name = "u2net"

    def _get_session(self):
        if self._session is not None:
            return self._session
        cache_dir = ROOT / "assets" / "models" / "rembg"
        cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ["U2NET_HOME"] = str(cache_dir)
        os.environ["REMBG_HOME"] = str(cache_dir)
        import rembg

        for candidate in ("birefnet-general", "u2net"):
            try:
                self._session = rembg.new_session(candidate)
                self._model_name = candidate
                print(f"  ✓ Hero Extraction Session: {candidate}")
                return self._session
            except Exception:
                continue
        raise RuntimeError("No rembg segmentation session could be initialized.")

    @staticmethod
    def refine_cutout_edges(cutout_rgba: Image.Image) -> Image.Image:
        """
        BiRefNet-style foreground edge refinement:
        1. Suppresses faint semi-transparent background ghosting (alpha < 140)
        2. Gently erodes 1px halo fringe and applies smooth bilateral feathering
        3. Color-decontaminates edge pixels to eliminate white/grey edge bleed
        """
        arr = np.array(cutout_rgba).astype(np.uint8)
        rgb = arr[:, :, :3].astype(np.float32)
        alpha = arr[:, :, 3]

        # Threshold weak ghosting
        alpha = np.where(alpha < 140, 0, alpha).astype(np.uint8)

        # Clean 1px outer fringe and smooth edge
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        eroded = cv2.erode(alpha, kernel, iterations=1)
        alpha_smooth = cv2.GaussianBlur(eroded, (3, 3), 0.7)

        # Decontaminate edge pixels toward interior foreground color
        edge_band = (alpha_smooth > 15) & (alpha_smooth < 245)
        if np.any(edge_band):
            blurred_fg = cv2.GaussianBlur(rgb, (7, 7), 2.0)
            rgb[edge_band] = 0.65 * rgb[edge_band] + 0.35 * blurred_fg[edge_band]

        out = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), alpha_smooth])
        im = Image.fromarray(out, mode="RGBA")
        bbox = im.getbbox()
        return im.crop(bbox) if bbox else im

    def extract_hero(self, src_path: Path, cache_path: Optional[Path] = None, force_refresh: bool = False) -> Image.Image:
        if cache_path and cache_path.exists() and not force_refresh:
            with Image.open(cache_path) as im:
                return self.refine_cutout_edges(im.convert("RGBA"))

        import rembg
        session = self._get_session()
        with Image.open(src_path) as raw_im:
            rgb = ImageOps.exif_transpose(raw_im).convert("RGB")
            raw_cutout = rembg.remove(rgb, session=session)

        refined = self.refine_cutout_edges(raw_cutout)
        if cache_path:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            refined.save(cache_path, format="PNG")
        return refined


birefnet_extractor = BiRefNetHeroExtractor()
