"""OpenCV image and video processing package."""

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

__all__ = [
    "BackgroundSubtractorMotionDetector",
    "ContourInfo",
    "ImageQualityMetrics",
    "KeyframeInfo",
    "MotionDetectionResult",
    "OpenCVProcessor",
    "TemplateMatchResult",
    "VideoMetadata",
    "opencv_processor",
]
