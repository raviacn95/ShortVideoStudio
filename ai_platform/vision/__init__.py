"""AI Platform Vision Subsystem.

Provides unified image processing, OCR, object/face detection, scene classification,
color harmony, perceptual similarity, and AI safety checks.
"""

from ai_platform.vision.opencv.processor import (
    BackgroundSubtractorMotionDetector,
    ContourInfo,
    ImageQualityMetrics,
    KeyframeInfo,
    MotionDetectionResult,
    OpenCVProcessor,
    TemplateMatchResult,
    VideoMetadata,
    opencv_processor,
)
from ai_platform.vision.ocr.reader import (
    BoundingBox,
    OCRReader,
    OCRResult,
    TextBlock,
    TextRegion,
    ocr_reader,
)
from ai_platform.vision.detection.detector import (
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
    # OpenCV
    "BackgroundSubtractorMotionDetector",
    "ContourInfo",
    "ImageQualityMetrics",
    "KeyframeInfo",
    "MotionDetectionResult",
    "OpenCVProcessor",
    "TemplateMatchResult",
    "VideoMetadata",
    "opencv_processor",
    # OCR
    "BoundingBox",
    "OCRReader",
    "OCRResult",
    "TextBlock",
    "TextRegion",
    "ocr_reader",
    # Detection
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
