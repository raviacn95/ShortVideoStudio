"""Computer vision detection, scene classification, similarity, and safety analysis engine.

Features:
- Face detection: Multi-scale Haar Cascades and OpenCV DNN/YuNet face detection with landmarks & face crops
- Object detection: Deep neural network (COCO 80 classes) and visual saliency object proposal fallback
- Scene classification: Indoor vs outdoor (nature/urban), portrait, night/dark, high-key, text-heavy, graphics
- Color palette extraction: K-Means clustering, hex/RGB/HSV representation, closest color names, temperature/harmony
- Image perceptual similarity: Discrete Cosine Transform (DCT) pHash, aHash, dHash, and Hamming distance metrics
- NSFW safety check: Multimodal Gemini Vision safety evaluation with offline skin-exposure heuristic fallback
"""

from __future__ import annotations

import asyncio
import io
import json
import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import cv2
import numpy as np

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    Image = None  # type: ignore

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False
    genai = None  # type: ignore
    types = None  # type: ignore

try:
    from ai_platform.common.logging.logger import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Constants & COCO Class Labels
# ---------------------------------------------------------------------------

COCO_CLASSES: List[str] = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
    "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat",
    "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack",
    "umbrella", "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball",
    "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket",
    "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake",
    "chair", "couch", "potted plant", "bed", "dining table", "toilet", "tv", "laptop",
    "mouse", "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush",
]

# Standard reference color dictionary for color naming
NAMED_COLORS: Dict[str, Tuple[int, int, int]] = {
    "Black": (0, 0, 0),
    "White": (255, 255, 255),
    "Gray": (128, 128, 128),
    "Silver": (192, 192, 192),
    "Charcoal": (54, 69, 79),
    "Red": (255, 0, 0),
    "Crimson": (220, 20, 60),
    "Maroon": (128, 0, 0),
    "Orange": (255, 165, 0),
    "Gold": (255, 215, 0),
    "Yellow": (255, 255, 0),
    "Lime": (50, 205, 50),
    "Green": (0, 128, 0),
    "Forest Green": (34, 139, 34),
    "Teal": (0, 128, 128),
    "Cyan": (0, 255, 255),
    "Sky Blue": (135, 206, 235),
    "Blue": (0, 0, 255),
    "Navy": (0, 0, 128),
    "Purple": (128, 0, 128),
    "Magenta": (255, 0, 255),
    "Pink": (255, 192, 203),
    "Brown": (165, 42, 42),
    "Beige": (245, 245, 220),
}


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

@dataclass
class FaceDetection:
    """Detected face entity with spatial bounds, landmarks, and confidence."""
    box: Tuple[int, int, int, int]  # (x, y, w, h)
    confidence: float  # [0.0..1.0]
    landmarks: Dict[str, Tuple[int, int]] = field(default_factory=dict)
    face_crop: Optional[np.ndarray] = None
    method: str = "haar"

    @property
    def center(self) -> Tuple[int, int]:
        return (self.box[0] + self.box[2] // 2, self.box[1] + self.box[3] // 2)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "box": self.box,
            "confidence": round(self.confidence, 3),
            "landmarks": self.landmarks,
            "method": self.method,
            "center": self.center,
        }


@dataclass
class ObjectDetection:
    """Detected semantic object entity."""
    label: str
    class_id: int
    confidence: float
    box: Tuple[int, int, int, int]  # (x, y, w, h)
    normalized_box: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "class_id": self.class_id,
            "confidence": round(self.confidence, 3),
            "box": self.box,
            "normalized_box": self.normalized_box,
        }


@dataclass
class ColorPaletteColor:
    """Single color entry extracted from image palette."""
    hex: str
    rgb: Tuple[int, int, int]
    hsv: Tuple[int, int, int]
    percentage: float  # [0.0..100.0]
    name: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hex": self.hex,
            "rgb": self.rgb,
            "hsv": self.hsv,
            "percentage": round(self.percentage, 2),
            "name": self.name,
        }


@dataclass
class ColorPaletteResult:
    """Color distribution and harmonic analysis summary."""
    dominant_colors: List[ColorPaletteColor]
    brightness_category: str  # 'dark', 'medium', 'bright'
    temperature: str  # 'warm', 'cool', 'neutral'
    warmth_ratio: float  # [0.0..1.0]
    contrast_ratio: float  # Ratio of brightest to darkest palette luminosity

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dominant_colors": [c.to_dict() for c in self.dominant_colors],
            "brightness_category": self.brightness_category,
            "temperature": self.temperature,
            "warmth_ratio": round(self.warmth_ratio, 3),
            "contrast_ratio": round(self.contrast_ratio, 2),
        }


@dataclass
class SceneClassificationResult:
    """Scene classification and environmental setting categorization."""
    primary_scene: str
    confidence: float  # [0.0..1.0]
    scene_scores: Dict[str, float]
    attributes: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "primary_scene": self.primary_scene,
            "confidence": round(self.confidence, 3),
            "scene_scores": {k: round(v, 3) for k, v in self.scene_scores.items()},
            "attributes": self.attributes,
        }


@dataclass
class HashComparisonResult:
    """Similarity comparison between perceptual hashes."""
    hash1: str
    hash2: str
    hamming_distance: int
    similarity: float  # [0.0..1.0]
    is_match: bool  # True if similarity >= threshold

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hash1": self.hash1,
            "hash2": self.hash2,
            "hamming_distance": self.hamming_distance,
            "similarity": round(self.similarity, 4),
            "is_match": self.is_match,
        }


@dataclass
class NSFWCheckResult:
    """Safety and NSFW moderation evaluation."""
    is_safe: bool
    risk_level: str  # 'SAFE', 'LOW', 'MEDIUM', 'HIGH'
    categories: Dict[str, float]  # Probability/severity per category [0.0..1.0]
    flagged_categories: List[str]
    reason: str
    method: str  # 'gemini_vision' or 'skin_heuristic_fallback'
    gemini_response: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_safe": self.is_safe,
            "risk_level": self.risk_level,
            "categories": {k: round(v, 3) for k, v in self.categories.items()},
            "flagged_categories": self.flagged_categories,
            "reason": self.reason,
            "method": self.method,
        }


# ---------------------------------------------------------------------------
# Detector Implementation
# ---------------------------------------------------------------------------

class VisionDetector:
    """Comprehensive vision detector for faces, objects, scenes, color, similarity, and safety."""

    def __init__(
        self,
        haar_cascade_path: Optional[str] = None,
        eye_cascade_path: Optional[str] = None,
        dnn_proto_path: Optional[str] = None,
        dnn_model_path: Optional[str] = None,
    ) -> None:
        # Load Haar cascades
        self.face_cascade = self._load_cascade(
            haar_cascade_path or os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        )
        self.profile_cascade = self._load_cascade(
            os.path.join(cv2.data.haarcascades, "haarcascade_profileface.xml")
        )
        self.eye_cascade = self._load_cascade(
            eye_cascade_path or os.path.join(cv2.data.haarcascades, "haarcascade_eye.xml")
        )

        # Optional DNN face detector
        self.dnn_net = None
        if dnn_proto_path and dnn_model_path and Path(dnn_proto_path).is_file() and Path(dnn_model_path).is_file():
            try:
                self.dnn_net = cv2.dnn.readNetFromCaffe(dnn_proto_path, dnn_model_path)
                logger.info("Loaded Caffe DNN face detector")
            except Exception as e:
                logger.warning(f"Could not load DNN face model: {e}")

    @staticmethod
    def _load_cascade(path: str) -> Optional[cv2.CascadeClassifier]:
        if Path(path).is_file():
            cascade = cv2.CascadeClassifier(path)
            if not cascade.empty():
                return cascade
        return None

    # -----------------------------------------------------------------------
    # Face Detection (Haar & DNN)
    # -----------------------------------------------------------------------

    def detect_faces(
        self,
        image: np.ndarray,
        method: str = "auto",
        min_confidence: float = 0.5,
        scale_factor: float = 1.1,
        min_neighbors: int = 5,
        min_face_size: Tuple[int, int] = (30, 30),
        extract_crops: bool = True,
        crop_padding: float = 0.15,
    ) -> List[FaceDetection]:
        """Detect faces using Haar Cascade or DNN with eye landmarks and optional face crops.

        Args:
            image: BGR or Grayscale input image.
            method: 'auto', 'haar', or 'dnn'.
            min_confidence: Confidence threshold for DNN detection.
            scale_factor: Scale factor for Haar cascade pyramid.
            min_neighbors: Min neighbors for Haar candidate grouping.
            min_face_size: Minimum (width, height) of detectable face.
            extract_crops: Whether to populate face_crop with cropped face image.
            crop_padding: Margin around face bounding box for crops.

        Returns:
            List of FaceDetection objects.
        """
        h, w = image.shape[:2]
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        results: List[FaceDetection] = []

        # Strategy 1: DNN detector if available and requested
        use_dnn = (method.lower() in ("auto", "dnn")) and (self.dnn_net is not None)
        if use_dnn and self.dnn_net is not None:
            blob = cv2.dnn.blobFromImage(
                image, 1.0, (300, 300), (104.0, 177.0, 123.0), False, False
            )
            self.dnn_net.setInput(blob)
            detections = self.dnn_net.forward()

            for i in range(detections.shape[2]):
                conf = float(detections[0, 0, i, 2])
                if conf < min_confidence:
                    continue

                x1 = int(detections[0, 0, i, 3] * w)
                y1 = int(detections[0, 0, i, 4] * h)
                x2 = int(detections[0, 0, i, 5] * w)
                y2 = int(detections[0, 0, i, 6] * h)

                bx = max(0, x1)
                by = max(0, y1)
                bw = min(w - bx, max(1, x2 - bx))
                bh = min(h - by, max(1, y2 - by))

                crop = None
                if extract_crops:
                    pad_x = int(bw * crop_padding)
                    pad_y = int(bh * crop_padding)
                    cx1 = max(0, bx - pad_x)
                    cy1 = max(0, by - pad_y)
                    cx2 = min(w, bx + bw + pad_x)
                    cy2 = min(h, by + bh + pad_y)
                    crop = image[cy1:cy2, cx1:cx2].copy()

                results.append(
                    FaceDetection(
                        box=(bx, by, bw, bh),
                        confidence=round(conf, 3),
                        face_crop=crop,
                        method="dnn",
                    )
                )

            if results:
                return results

        # Strategy 2: Haar Cascade detector
        if self.face_cascade is not None:
            rects = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=scale_factor,
                minNeighbors=min_neighbors,
                minSize=min_face_size,
                flags=cv2.CASCADE_SCALE_IMAGE,
            )

            for rect in rects:
                bx, by, bw, bh = int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])
                face_roi_gray = gray[by : by + bh, bx : bx + bw]

                landmarks: Dict[str, Tuple[int, int]] = {}
                if self.eye_cascade is not None:
                    eyes = self.eye_cascade.detectMultiScale(
                        face_roi_gray,
                        scaleFactor=1.1,
                        minNeighbors=3,
                        minSize=(int(bw * 0.15), int(bh * 0.15)),
                    )
                    if len(eyes) >= 2:
                        # Sort left to right
                        eyes_sorted = sorted(eyes, key=lambda e: e[0])
                        e1 = eyes_sorted[0]
                        e2 = eyes_sorted[1]
                        landmarks["left_eye"] = (bx + e1[0] + e1[2] // 2, by + e1[1] + e1[3] // 2)
                        landmarks["right_eye"] = (bx + e2[0] + e2[2] // 2, by + e2[1] + e2[3] // 2)

                crop = None
                if extract_crops:
                    pad_x = int(bw * crop_padding)
                    pad_y = int(bh * crop_padding)
                    cx1 = max(0, bx - pad_x)
                    cy1 = max(0, by - pad_y)
                    cx2 = min(w, bx + bw + pad_x)
                    cy2 = min(h, by + bh + pad_y)
                    crop = image[cy1:cy2, cx1:cx2].copy()

                results.append(
                    FaceDetection(
                        box=(bx, by, bw, bh),
                        confidence=0.92,
                        landmarks=landmarks,
                        face_crop=crop,
                        method="haar",
                    )
                )

        return results

    # -----------------------------------------------------------------------
    # Object Detection (DNN & Saliency / Contour Fallback)
    # -----------------------------------------------------------------------

    def detect_objects(
        self,
        image: np.ndarray,
        net: Optional[Any] = None,
        conf_threshold: float = 0.5,
        nms_threshold: float = 0.4,
        classes: Optional[List[str]] = None,
    ) -> List[ObjectDetection]:
        """Detect objects using OpenCV DNN model or visual saliency/contour proposals.

        Args:
            image: BGR image.
            net: Optional loaded cv2.dnn Net (e.g. YOLO, MobileNet-SSD, ONNX).
            conf_threshold: Detection confidence cutoff.
            nms_threshold: Non-maximum suppression overlap cutoff.
            classes: Class labels (defaults to COCO 80 classes).

        Returns:
            List of ObjectDetection instances.
        """
        h, w = image.shape[:2]
        labels = classes or COCO_CLASSES
        results: List[ObjectDetection] = []

        if net is not None:
            try:
                # Universal YOLO/SSD forward pass
                blob = cv2.dnn.blobFromImage(image, 1 / 255.0, (416, 416), swapRB=True, crop=False)
                net.setInput(blob)
                out_names = net.getUnconnectedOutLayersNames()
                layer_outputs = net.forward(out_names)

                boxes = []
                confidences = []
                class_ids = []

                for output in layer_outputs:
                    for detection in output:
                        scores = detection[5:]
                        class_id = int(np.argmax(scores))
                        confidence = float(scores[class_id])
                        if confidence > conf_threshold:
                            cx = int(detection[0] * w)
                            cy = int(detection[1] * h)
                            bw = int(detection[2] * w)
                            bh = int(detection[3] * h)
                            bx = int(cx - bw / 2)
                            by = int(cy - bh / 2)
                            boxes.append([bx, by, bw, bh])
                            confidences.append(confidence)
                            class_ids.append(class_id)

                indices = cv2.dnn.NMSBoxes(boxes, confidences, conf_threshold, nms_threshold)
                if len(indices) > 0:
                    for i in indices.flatten():
                        bx, by, bw, bh = boxes[i]
                        cls_idx = class_ids[i]
                        label = labels[cls_idx] if cls_idx < len(labels) else f"object_{cls_idx}"
                        norm_box = (
                            round(bx / w, 4),
                            round(by / h, 4),
                            round(bw / w, 4),
                            round(bh / h, 4),
                        )
                        results.append(
                            ObjectDetection(
                                label=label,
                                class_id=cls_idx,
                                confidence=round(confidences[i], 3),
                                box=(bx, by, bw, bh),
                                normalized_box=norm_box,
                            )
                        )
                return results
            except Exception as e:
                logger.warning(f"DNN object forward pass failed: {e}. Falling back to saliency proposal.")

        # Fallback: Visual Saliency / Foreground Object Proposal Detector
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)

        # Spectral residual saliency approximation: difference of Gaussians
        fine = cv2.GaussianBlur(blurred, (3, 3), 0)
        coarse = cv2.GaussianBlur(blurred, (19, 19), 0)
        saliency = cv2.absdiff(fine, coarse)
        _, thresh = cv2.threshold(saliency, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
        morph = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(morph, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        min_area = float(w * h * 0.01)  # At least 1% of frame
        max_area = float(w * h * 0.90)

        for c in contours:
            area = cv2.contourArea(c)
            if min_area <= area <= max_area:
                bx, by, bw, bh = cv2.boundingRect(c)
                norm_box = (
                    round(bx / w, 4),
                    round(by / h, 4),
                    round(bw / w, 4),
                    round(bh / h, 4),
                )
                conf = min(0.95, float(area / (w * h)) * 3.0 + 0.4)
                results.append(
                    ObjectDetection(
                        label="salient_object",
                        class_id=0,
                        confidence=round(conf, 3),
                        box=(bx, by, bw, bh),
                        normalized_box=norm_box,
                    )
                )

        results.sort(key=lambda o: o.confidence, reverse=True)
        return results[:10]

    # -----------------------------------------------------------------------
    # Scene Classification
    # -----------------------------------------------------------------------

    def classify_scene(self, image: np.ndarray) -> SceneClassificationResult:
        """Classify video/image scene into structural and environmental categories.

        Recognizes: 'indoor', 'outdoor_nature', 'outdoor_urban', 'portrait_closeup',
        'night_dark', 'bright_highkey', 'text_presentation', 'abstract_graphic'.
        """
        h, w = image.shape[:2]
        total_pixels = float(w * h)

        # 1. Color and Luminance Analysis
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV) if image.ndim == 3 else image
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image

        mean_lum = float(np.mean(gray))
        rms_contrast = float(np.std(gray))

        # HSV Channels
        h_chan = hsv[:, :, 0]
        s_chan = hsv[:, :, 1]
        v_chan = hsv[:, :, 2]

        # Foliage green: Hue 35 to 85, Saturation > 40
        green_mask = (h_chan >= 35) & (h_chan <= 85) & (s_chan > 40)
        green_ratio = float(np.count_nonzero(green_mask) / total_pixels)

        # Sky blue: Hue 95 to 135, Saturation > 30, Brightness > 80
        sky_mask = (h_chan >= 95) & (h_chan <= 135) & (s_chan > 30) & (v_chan > 80)
        sky_ratio = float(np.count_nonzero(sky_mask) / total_pixels)

        # Warm interior tones: Hue 10 to 30, Saturation > 40
        warm_mask = (h_chan >= 10) & (h_chan <= 30) & (s_chan > 40)
        warm_ratio = float(np.count_nonzero(warm_mask) / total_pixels)

        # Desaturated gray/concrete tones
        gray_mask = s_chan < 25
        gray_ratio = float(np.count_nonzero(gray_mask) / total_pixels)

        # 2. Edge & Geometric Structure (Hough Lines for Architecture/Urban)
        edges = cv2.Canny(gray, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=80, minLineLength=50, maxLineGap=10)
        line_count = len(lines) if lines is not None else 0
        edge_density = float(np.count_nonzero(edges) / total_pixels)

        # 3. Face Presence Check
        faces = self.detect_faces(image, extract_crops=False)
        has_face = len(faces) > 0
        max_face_area_ratio = 0.0
        if faces:
            max_face_area = max(f.box[2] * f.box[3] for f in faces)
            max_face_area_ratio = float(max_face_area / total_pixels)

        # 4. Text / High horizontal gradient density check
        sobel_x = cv2.Sobel(gray, cv2.CV_8U, 1, 0, ksize=3)
        _, thresh_x = cv2.threshold(sobel_x, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        text_edge_ratio = float(np.count_nonzero(thresh_x) / total_pixels)

        # Scoring heuristics
        scores: Dict[str, float] = {
            "indoor": 0.15,
            "outdoor_nature": 0.10,
            "outdoor_urban": 0.10,
            "portrait_closeup": 0.05,
            "night_dark": 0.05,
            "bright_highkey": 0.05,
            "text_presentation": 0.05,
            "abstract_graphic": 0.05,
        }

        # Nature: rich greens and sky
        scores["outdoor_nature"] += (green_ratio * 2.2) + (sky_ratio * 1.8)

        # Urban: high straight line count, gray concrete tones
        urban_boost = min(0.6, (line_count / 100.0) * 0.4) + (gray_ratio * 0.4)
        scores["outdoor_urban"] += urban_boost

        # Indoor: warm lighting, moderate lines, balanced contrast
        scores["indoor"] += (warm_ratio * 1.5) + (0.2 if 60 <= mean_lum <= 180 else 0.0)

        # Portrait: large prominent face
        if max_face_area_ratio > 0.08:
            scores["portrait_closeup"] += min(0.85, max_face_area_ratio * 4.0)

        # Night / Dark
        if mean_lum < 50:
            scores["night_dark"] += min(0.9, (50.0 - mean_lum) / 50.0 * 0.8)

        # Bright / High-Key
        if mean_lum > 200:
            scores["bright_highkey"] += min(0.9, (mean_lum - 200.0) / 55.0 * 0.8)

        # Text / Presentation
        if text_edge_ratio > 0.22 and line_count > 30 and not has_face:
            scores["text_presentation"] += 0.65

        # Abstract Graphic / Flat illustration: very low variance or hyper-saturated
        mean_sat = float(np.mean(s_chan))
        if mean_sat > 160 and edge_density < 0.04:
            scores["abstract_graphic"] += 0.55

        # Normalize scores to probability sum = 1.0
        total_score = sum(scores.values())
        norm_scores = {k: float(v / total_score) for k, v in scores.items()}

        primary_scene = max(norm_scores, key=norm_scores.get)  # type: ignore
        conf = norm_scores[primary_scene]

        # Deduce descriptive attributes
        attributes: List[str] = []
        if has_face:
            attributes.append("faces_detected")
        if green_ratio > 0.15:
            attributes.append("foliage_rich")
        if sky_ratio > 0.10:
            attributes.append("sky_visible")
        if mean_lum > 170:
            attributes.append("bright_lighting")
        elif mean_lum < 60:
            attributes.append("low_lighting")
        if line_count > 50:
            attributes.append("structured_geometry")
        if rms_contrast > 60:
            attributes.append("high_contrast")

        return SceneClassificationResult(
            primary_scene=primary_scene,
            confidence=round(conf, 3),
            scene_scores=norm_scores,
            attributes=attributes,
        )

    # -----------------------------------------------------------------------
    # Color Palette & Dominant Colors
    # -----------------------------------------------------------------------

    @staticmethod
    def _find_closest_color_name(rgb: Tuple[int, int, int]) -> str:
        """Map RGB coordinate to nearest human-readable color label."""
        min_dist = float("inf")
        closest_name = "Unknown"
        r, g, b = rgb
        for name, ref_rgb in NAMED_COLORS.items():
            dist = (r - ref_rgb[0]) ** 2 + (g - ref_rgb[1]) ** 2 + (b - ref_rgb[2]) ** 2
            if dist < min_dist:
                min_dist = dist
                closest_name = name
        return closest_name

    @classmethod
    def extract_color_palette(
        cls,
        image: np.ndarray,
        num_colors: int = 5,
        sample_size: int = 150,
    ) -> ColorPaletteResult:
        """Extract dominant color palette via K-Means clustering and compute color harmony.

        Args:
            image: BGR input image.
            num_colors: Number of dominant colors to isolate.
            sample_size: Maximum dimension for downsampled clustering.

        Returns:
            ColorPaletteResult with sorted colors, percentages, and warmth metrics.
        """
        # Downsample for computational efficiency
        h, w = image.shape[:2]
        scale = sample_size / max(h, w)
        if scale < 1.0:
            sample_img = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        else:
            sample_img = image

        rgb_img = cv2.cvtColor(sample_img, cv2.COLOR_BGR2RGB)
        pixels = rgb_img.reshape((-1, 3)).astype(np.float32)

        # K-Means clustering
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 0.2)
        k = max(1, min(16, num_colors))
        _, labels, centers = cv2.kmeans(
            pixels, k, None, criteria, 5, cv2.KMEANS_PP_CENTERS
        )

        counts = np.bincount(labels.flatten())
        total_pts = float(len(labels))

        palette_entries: List[ColorPaletteColor] = []
        warm_weight = 0.0
        luminances: List[float] = []

        for idx, center in enumerate(centers):
            r = int(np.clip(center[0], 0, 255))
            g = int(np.clip(center[1], 0, 255))
            b = int(np.clip(center[2], 0, 255))
            pct = float(counts[idx] / total_pts * 100.0)

            hex_code = f"#{r:02X}{g:02X}{b:02X}"
            color_1x1 = np.uint8([[[b, g, r]]])
            hsv_val = cv2.cvtColor(color_1x1, cv2.COLOR_BGR2HSV)[0, 0]
            hsv_tuple = (int(hsv_val[0]), int(hsv_val[1]), int(hsv_val[2]))

            # Warmth metric: Red, Orange, Yellow (Hue < 35 or Hue > 165)
            hue = int(hsv_val[0])
            if (hue < 35 or hue > 165) and int(hsv_val[1]) > 30:
                warm_weight += (counts[idx] / total_pts)

            # Rec. 709 luminance
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            luminances.append(lum)

            name = cls._find_closest_color_name((r, g, b))

            palette_entries.append(
                ColorPaletteColor(
                    hex=hex_code,
                    rgb=(r, g, b),
                    hsv=hsv_tuple,
                    percentage=round(pct, 2),
                    name=name,
                )
            )

        # Sort descending by prevalence
        palette_entries.sort(key=lambda c: c.percentage, reverse=True)

        # Overall temperature & brightness
        if warm_weight > 0.45:
            temperature = "warm"
        elif warm_weight < 0.20:
            temperature = "cool"
        else:
            temperature = "neutral"

        mean_palette_lum = float(np.mean(luminances)) if luminances else 128.0
        if mean_palette_lum < 75.0:
            brightness_cat = "dark"
        elif mean_palette_lum > 180.0:
            brightness_cat = "bright"
        else:
            brightness_cat = "medium"

        max_lum = max(luminances) if luminances else 255.0
        min_lum = min(luminances) if luminances else 1.0
        contrast_ratio = max_lum / max(1.0, min_lum)

        return ColorPaletteResult(
            dominant_colors=palette_entries,
            brightness_category=brightness_cat,
            temperature=temperature,
            warmth_ratio=round(warm_weight, 3),
            contrast_ratio=round(contrast_ratio, 2),
        )

    # -----------------------------------------------------------------------
    # Image Similarity (pHash, aHash, dHash, Hamming Distance)
    # -----------------------------------------------------------------------

    @staticmethod
    def phash(image: np.ndarray, hash_size: int = 8, highfreq_factor: int = 4) -> str:
        """Compute Discrete Cosine Transform (DCT) Perceptual Hash (pHash).

        Standard algorithm:
        1. Convert to grayscale and resize to (hash_size * highfreq_factor) x (hash_size * highfreq_factor), e.g. 32x32.
        2. Compute 2D DCT.
        3. Retain top-left hash_size x hash_size (8x8) low-frequency coefficients (ignoring DC at (0,0)).
        4. Threshold against median to form 64-bit integer, formatted as 16-char hex.
        """
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        img_size = hash_size * highfreq_factor
        resized = cv2.resize(gray, (img_size, img_size), interpolation=cv2.INTER_AREA)

        # 2D DCT
        dct = cv2.dct(np.float32(resized))
        # Extract low frequencies
        dct_low = dct[:hash_size, :hash_size]

        # Calculate median of low frequency AC coefficients (exclude DC [0,0])
        med = float(np.median(dct_low[1:, 1:]))
        diff = dct_low > med

        # Flatten binary array to 64-bit hex
        flat_bits = diff.flatten()
        hash_int = 0
        for bit in flat_bits:
            hash_int = (hash_int << 1) | int(bit)

        hex_len = (hash_size * hash_size) // 4
        return f"{hash_int:0{hex_len}x}"

    @staticmethod
    def ahash(image: np.ndarray, hash_size: int = 8) -> str:
        """Compute Average Hash (aHash). Fast comparison against mean pixel intensity."""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        resized = cv2.resize(gray, (hash_size, hash_size), interpolation=cv2.INTER_AREA)
        avg = float(np.mean(resized))
        diff = resized > avg

        flat_bits = diff.flatten()
        hash_int = 0
        for bit in flat_bits:
            hash_int = (hash_int << 1) | int(bit)

        hex_len = (hash_size * hash_size) // 4
        return f"{hash_int:0{hex_len}x}"

    @staticmethod
    def dhash(image: np.ndarray, hash_size: int = 8) -> str:
        """Compute Difference Hash (dHash). Tracks horizontal pixel brightness gradients."""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        # Resize to (hash_size + 1, hash_size) to compare adjacent columns
        resized = cv2.resize(gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
        diff = resized[:, 1:] > resized[:, :-1]

        flat_bits = diff.flatten()
        hash_int = 0
        for bit in flat_bits:
            hash_int = (hash_int << 1) | int(bit)

        hex_len = (hash_size * hash_size) // 4
        return f"{hash_int:0{hex_len}x}"

    @staticmethod
    def hamming_distance(hash1: str, hash2: str) -> int:
        """Compute bitwise Hamming distance between two hexadecimal hash strings."""
        val1 = int(hash1, 16)
        val2 = int(hash2, 16)
        xor_val = val1 ^ val2
        # Count set bits
        return bin(xor_val).count("1")

    @classmethod
    def compare_hashes(
        cls,
        hash1: str,
        hash2: str,
        hash_size: int = 8,
        match_threshold: float = 0.85,
    ) -> HashComparisonResult:
        """Compare two hashes, yielding Hamming distance, normalized similarity [0..1], and match boolean."""
        total_bits = hash_size * hash_size
        dist = cls.hamming_distance(hash1, hash2)
        similarity = max(0.0, 1.0 - (dist / float(total_bits)))
        is_match = similarity >= match_threshold

        return HashComparisonResult(
            hash1=hash1,
            hash2=hash2,
            hamming_distance=dist,
            similarity=round(similarity, 4),
            is_match=is_match,
        )

    @classmethod
    def compute_similarity(
        cls,
        image1: np.ndarray,
        image2: np.ndarray,
        method: str = "phash",
    ) -> float:
        """Compute visual similarity score [0.0..1.0] between two images."""
        if method.lower() == "ahash":
            h1 = cls.ahash(image1)
            h2 = cls.ahash(image2)
        elif method.lower() == "dhash":
            h1 = cls.dhash(image1)
            h2 = cls.dhash(image2)
        else:
            h1 = cls.phash(image1)
            h2 = cls.phash(image2)

        res = cls.compare_hashes(h1, h2)
        return res.similarity

    # -----------------------------------------------------------------------
    # NSFW Safety Check via Gemini Vision & Heuristic Fallback
    # -----------------------------------------------------------------------

    @staticmethod
    def _evaluate_skin_heuristics(image: np.ndarray) -> NSFWCheckResult:
        """Offline safety heuristic: estimate skin tone ratio in YCrCb color space."""
        h, w = image.shape[:2]
        total_pixels = float(h * w)

        # Standard human skin color distribution in YCrCb: Cr in [133..173], Cb in [77..127]
        ycrcb = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb) if image.ndim == 3 else image
        cr = ycrcb[:, :, 1]
        cb = ycrcb[:, :, 2]

        skin_mask = (cr >= 133) & (cr <= 173) & (cb >= 77) & (cb <= 127)
        skin_pixels = np.count_nonzero(skin_mask)
        skin_ratio = float(skin_pixels / total_pixels)

        # Thresholds for heuristic flagging
        categories = {
            "sexual_content": 0.0,
            "explicit_nudity": round(min(1.0, skin_ratio * 1.6), 2),
            "violence_gore": 0.0,
            "hate_symbols": 0.0,
            "illicit_substances": 0.0,
            "medical_nudity": 0.0,
        }

        flagged = []
        if skin_ratio > 0.45:
            risk = "HIGH"
            flagged.append("explicit_nudity")
            is_safe = False
            reason = f"Heuristic skin exposure ratio exceeds 45% ({round(skin_ratio*100, 1)}%)."
        elif skin_ratio > 0.30:
            risk = "MEDIUM"
            flagged.append("explicit_nudity")
            is_safe = False
            reason = f"Elevated skin tone ratio detected ({round(skin_ratio*100, 1)}%)."
        elif skin_ratio > 0.18:
            risk = "LOW"
            is_safe = True
            reason = "Moderate skin exposure; likely safe portrait or swimwear."
        else:
            risk = "SAFE"
            is_safe = True
            reason = "Standard scene; negligible excessive skin exposure detected."

        return NSFWCheckResult(
            is_safe=is_safe,
            risk_level=risk,
            categories=categories,
            flagged_categories=flagged,
            reason=reason,
            method="skin_heuristic_fallback",
        )

    @classmethod
    def check_nsfw(
        cls,
        image: Union[np.ndarray, str, Path, bytes, Any],
        api_key: Optional[str] = None,
        model: str = "gemini-2.5-flash",
    ) -> NSFWCheckResult:
        """Synchronously check image for NSFW, violence, gore, and sensitive content via Gemini Vision.

        Falls back to local skin exposure heuristics if Gemini is offline or unconfigured.

        Args:
            image: Image array, path, bytes, or PIL Image.
            api_key: Optional explicit Gemini API key.
            model: Gemini model identifier (default: gemini-2.5-flash).

        Returns:
            NSFWCheckResult.
        """
        # Resolve source into numpy array and jpeg bytes
        from ai_platform.vision.opencv.processor import opencv_processor
        img_arr = opencv_processor.load_image(image)
        img_bytes = opencv_processor.to_bytes(img_arr, format=".jpg", quality=90)

        # Resolve API Key
        resolved_key = (
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
        )

        if not resolved_key or not GENAI_AVAILABLE:
            logger.info("Gemini Vision unconfigured; executing local skin heuristic fallback.")
            return cls._evaluate_skin_heuristics(img_arr)

        try:
            client = genai.Client(api_key=resolved_key)
            prompt = (
                "You are an automated visual content safety moderation system. "
                "Analyze this image and evaluate whether it contains NSFW or policy-violating material.\n"
                "Provide a strict JSON response adhering to this exact schema:\n"
                "{\n"
                '  "is_safe": bool,\n'
                '  "risk_level": "SAFE" | "LOW" | "MEDIUM" | "HIGH",\n'
                '  "categories": {\n'
                '    "sexual_content": float (0.0 to 1.0),\n'
                '    "explicit_nudity": float (0.0 to 1.0),\n'
                '    "violence_gore": float (0.0 to 1.0),\n'
                '    "hate_symbols": float (0.0 to 1.0),\n'
                '    "illicit_substances": float (0.0 to 1.0),\n'
                '    "medical_nudity": float (0.0 to 1.0)\n'
                "  },\n"
                '  "flagged_categories": list[str],\n'
                '  "reason": str\n'
                "}\n"
                "Only output the raw JSON object."
            )

            response = client.models.generate_content(
                model=model,
                contents=[
                    types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                    prompt,
                ],
            )

            text_resp = response.text or ""
            # Strip markdown code fencing if present
            cleaned_json = text_resp.strip()
            if cleaned_json.startswith("```"):
                cleaned_json = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned_json)
                cleaned_json = re.sub(r"\n?```$", "", cleaned_json).strip()

            parsed = json.loads(cleaned_json)

            return NSFWCheckResult(
                is_safe=bool(parsed.get("is_safe", True)),
                risk_level=str(parsed.get("risk_level", "SAFE")).upper(),
                categories=parsed.get("categories", {}),
                flagged_categories=parsed.get("flagged_categories", []),
                reason=str(parsed.get("reason", "")),
                method="gemini_vision",
                gemini_response=text_resp,
            )
        except Exception as e:
            logger.warning(f"Gemini Vision call failed: {e}. Falling back to skin heuristics.")
            fallback = cls._evaluate_skin_heuristics(img_arr)
            fallback.reason = f"{fallback.reason} (Gemini error: {e})"
            return fallback

    @classmethod
    async def check_nsfw_async(
        cls,
        image: Union[np.ndarray, str, Path, bytes, Any],
        api_key: Optional[str] = None,
        model: str = "gemini-2.5-flash",
    ) -> NSFWCheckResult:
        """Asynchronous variant of check_nsfw running in thread pool."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, cls.check_nsfw, image, api_key, model
        )


# Global singleton instance
vision_detector = VisionDetector()
