"""
clip_frame_selector.py — CLIP-Powered Automatic Best Frame & Photo Selector
===========================================================================
Extracts keyframes from the rendered video + topic photo library and ranks them
using OpenAI CLIP (via transformers) against curiosity, drama, and clarity prompts.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import cv2
import numpy as np
from PIL import Image


@dataclass
class RankedVisualCandidate:
    image_path: Path
    clip_curiosity_score: float
    visual_clarity_score: float
    combined_score: float
    top_concept: str


class CLIPFrameSelector:
    def __init__(self):
        self._model = None
        self._processor = None
        self._load_attempted = False

    def _ensure_clip_loaded(self) -> bool:
        if self._model is not None:
            return True
        if self._load_attempted:
            return False
        self._load_attempted = True
        try:
            from transformers import CLIPModel, CLIPProcessor
            model_id = "openai/clip-vit-base-patch32"
            self._processor = CLIPProcessor.from_pretrained(model_id)
            self._model = CLIPModel.from_pretrained(model_id)
            self._model.eval()
            return True
        except Exception as exc:
            print(f"  ⚠️ CLIP model unavailable ({exc}); using perceptual saliency fallback.")
            return False

    @staticmethod
    def extract_video_keyframes(video_path: Path, out_dir: Path, max_frames: int = 10) -> List[Path]:
        """Extracts evenly spaced keyframes from a video for CLIP ranking."""
        if not video_path.exists():
            return []
        out_dir.mkdir(parents=True, exist_ok=True)
        cap = cv2.VideoCapture(str(video_path))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total <= 0:
            cap.release()
            return []
        indices = np.linspace(int(total * 0.05), int(total * 0.95), max_frames, dtype=int)
        saved: List[Path] = []
        for idx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
            ok, frame = cap.read()
            if ok and frame is not None:
                p = out_dir / f"keyframe_{int(idx):05d}.jpg"
                cv2.imwrite(str(p), frame)
                saved.append(p)
        cap.release()
        return saved

    @staticmethod
    def _compute_clarity_score(img_path: Path) -> float:
        img = cv2.imread(str(img_path))
        if img is None:
            return 0.0
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        contrast = float(np.std(gray))
        # Normalize to 0..1
        return float(min(1.0, (lap_var / 600.0) * 0.5 + (contrast / 75.0) * 0.5))

    def rank_candidates(
        self,
        candidate_paths: List[Path],
        positive_prompts: Optional[List[str]] = None,
        negative_prompts: Optional[List[str]] = None,
    ) -> List[RankedVisualCandidate]:
        """Ranks candidate images by CLIP semantic match + visual clarity."""
        valid = [p for p in candidate_paths if p.exists() and p.is_file()]
        if not valid:
            return []

        pos_prompts = positive_prompts or [
            "a dramatic spacecraft, lunar lander, or rover isolated in space",
            "historic space exploration breakthrough on the moon",
            "astronaut survival and high stakes mission",
        ]
        neg_prompts = negative_prompts or [
            "cluttered indoor warehouse ceiling with wires and text diagram",
            "infographic slide with lots of small text",
        ]
        all_prompts = pos_prompts + neg_prompts

        clip_ok = self._ensure_clip_loaded()
        results: List[RankedVisualCandidate] = []

        if clip_ok:
            import torch
            images = []
            kept_paths = []
            for p in valid:
                try:
                    images.append(Image.open(p).convert("RGB"))
                    kept_paths.append(p)
                except Exception:
                    continue

            if images:
                inputs = self._processor(text=all_prompts, images=images, return_tensors="pt", padding=True)
                with torch.no_grad():
                    outputs = self._model(**inputs)
                    probs = outputs.logits_per_image.softmax(dim=1).cpu().numpy()

                n_pos = len(pos_prompts)
                for idx, p in enumerate(kept_paths):
                    pos_score = float(np.sum(probs[idx, :n_pos]))
                    best_idx = int(np.argmax(probs[idx, :n_pos]))
                    clarity = self._compute_clarity_score(p)
                    combined = pos_score * 0.75 + clarity * 0.25
                    results.append(
                        RankedVisualCandidate(
                            image_path=p,
                            clip_curiosity_score=round(pos_score, 4),
                            visual_clarity_score=round(clarity, 4),
                            combined_score=round(combined, 4),
                            top_concept=pos_prompts[best_idx],
                        )
                    )
        else:
            for p in valid:
                clarity = self._compute_clarity_score(p)
                results.append(
                    RankedVisualCandidate(
                        image_path=p,
                        clip_curiosity_score=0.5,
                        visual_clarity_score=round(clarity, 4),
                        combined_score=round(clarity, 4),
                        top_concept="perceptual_clarity",
                    )
                )

        results.sort(key=lambda r: r.combined_score, reverse=True)
        return results


clip_frame_selector = CLIPFrameSelector()
