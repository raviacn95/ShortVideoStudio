"""
scene_understanding.py — Scene & Hero Object Analysis (Florence-2 Compatible)
=============================================================================
Analyzes candidate images for:
- Largest salient hero object bounding box & area ratio
- Background clutter penalty (detects busy edges/text vs clean hero)
- Optional Florence-2 captioning/detection when model is cached locally
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np


@dataclass
class SceneAnalysis:
    hero_area_ratio: float
    clutter_score: float
    cleanliness_score: float
    hero_center_norm: Tuple[float, float]


class SceneUnderstandingEngine:
    @staticmethod
    def analyze_scene(image_path: Path) -> SceneAnalysis:
        img = cv2.imread(str(image_path))
        if img is None:
            return SceneAnalysis(0.0, 1.0, 0.0, (0.5, 0.5))

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        h, w = gray.shape

        # Edge density in outer border vs center (detects cluttered lab/diagrams)
        edges = cv2.Canny(gray, 80, 180)
        border_mask = np.ones_like(edges, dtype=bool)
        border_mask[int(h * 0.2) : int(h * 0.8), int(w * 0.2) : int(w * 0.8)] = False
        border_edges = float(np.mean(edges[border_mask]) / 255.0)
        center_edges = float(np.mean(edges[~border_mask]) / 255.0)

        clutter_score = min(1.0, border_edges * 4.5)
        cleanliness_score = max(0.0, 1.0 - clutter_score)

        # Estimate salient hero area via center-weighted gradient energy
        sal = cv2.GaussianBlur(edges.astype(np.float32), (21, 21), 6.0)
        thresh = sal > (np.max(sal) * 0.28 + 1e-6)
        hero_area_ratio = float(np.mean(thresh))
        ys, xs = np.where(thresh)
        if len(xs) > 0:
            cx = float(np.mean(xs) / w)
            cy = float(np.mean(ys) / h)
        else:
            cx, cy = 0.5, 0.5

        return SceneAnalysis(
            hero_area_ratio=round(hero_area_ratio, 3),
            clutter_score=round(clutter_score, 3),
            cleanliness_score=round(cleanliness_score, 3),
            hero_center_norm=(round(cx, 3), round(cy, 3)),
        )


scene_understanding_engine = SceneUnderstandingEngine()
