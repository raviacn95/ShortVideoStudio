"""
emotion_detector.py — Face, Eye-Contact & Emotion Scoring Engine
================================================================
Scores candidate frames/images for human presence, face size, eye contact,
and expression energy using OpenCV cascades.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2


@dataclass
class EmotionScore:
    face_count: int
    face_size_score: float
    eye_contact_score: float
    emotion_score: float
    overall_human_score: float


class EmotionDetector:
    def __init__(self):
        self._face_cascade = None
        self._eye_cascade = None
        self._smile_cascade = None
        if hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data"):
            cascades = Path(cv2.data.haarcascades)
            self._face_cascade = cv2.CascadeClassifier(str(cascades / "haarcascade_frontalface_default.xml"))
            self._eye_cascade = cv2.CascadeClassifier(str(cascades / "haarcascade_eye.xml"))
            self._smile_cascade = cv2.CascadeClassifier(str(cascades / "haarcascade_smile.xml"))

    def score_image(self, image_path: Path) -> EmotionScore:
        img = cv2.imread(str(image_path))
        if img is None:
            return EmotionScore(0, 0.0, 0.0, 0.0, 0.0)

        if self._face_cascade is None or self._face_cascade.empty():
            # Fallback human/warmth presence heuristic via YCrCb skin-tone cluster detection
            ycrcb = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
            cr = ycrcb[:, :, 1]
            cb = ycrcb[:, :, 2]
            skin_mask = (cr >= 133) & (cr <= 173) & (cb >= 77) & (cb <= 127)
            skin_ratio = float(skin_mask.mean())
            if skin_ratio > 0.04:
                score = min(8.5, skin_ratio * 45.0)
                return EmotionScore(1, round(score, 2), 6.0, 6.5, round(score, 2))
            return EmotionScore(0, 0.0, 0.0, 0.0, 0.0)

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        h, w = gray.shape
        faces = self._face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(40, 40))

        if len(faces) == 0:
            return EmotionScore(0, 0.0, 0.0, 0.0, 0.0)

        # Evaluate largest face
        x, y, fw, fh = max(faces, key=lambda b: b[2] * b[3])
        face_ratio = (fw * fh) / float(w * h)
        face_size_score = min(10.0, face_ratio * 80.0)

        roi_gray = gray[y : y + fh, x : x + fw]
        eyes = self._eye_cascade.detectMultiScale(roi_gray, scaleFactor=1.1, minNeighbors=4)
        eye_contact_score = 9.0 if len(eyes) >= 2 else (5.5 if len(eyes) == 1 else 2.0)

        smiles = self._smile_cascade.detectMultiScale(roi_gray, scaleFactor=1.7, minNeighbors=18)
        emotion_score = 8.5 if len(smiles) > 0 else 6.0

        overall = round(face_size_score * 0.4 + eye_contact_score * 0.35 + emotion_score * 0.25, 2)
        return EmotionScore(
            face_count=len(faces),
            face_size_score=round(face_size_score, 2),
            eye_contact_score=round(eye_contact_score, 2),
            emotion_score=round(emotion_score, 2),
            overall_human_score=overall,
        )


emotion_detector = EmotionDetector()
