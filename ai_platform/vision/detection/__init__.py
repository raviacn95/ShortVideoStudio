"""Detection, scene classification, similarity, and safety package."""

from ai_platform.vision.detection.detector import (
    COCO_CLASSES,
    ColorPaletteColor,
    ColorPaletteResult,
    FaceDetection,
    HashComparisonResult,
    NSFWCheckResult,
    ObjectDetection,
    SceneClassificationResult,
    VisionDetector,
    vision_detector,
)

__all__ = [
    "COCO_CLASSES",
    "ColorPaletteColor",
    "ColorPaletteResult",
    "FaceDetection",
    "HashComparisonResult",
    "NSFWCheckResult",
    "ObjectDetection",
    "SceneClassificationResult",
    "VisionDetector",
    "vision_detector",
]
