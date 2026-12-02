"""OCR text extraction package."""

from ai_platform.vision.ocr.reader import (
    BoundingBox,
    OCRReader,
    OCRResult,
    TextBlock,
    TextRegion,
    normalize_languages_for_easyocr,
    normalize_languages_for_tesseract,
    ocr_reader,
)

__all__ = [
    "BoundingBox",
    "OCRReader",
    "OCRResult",
    "TextBlock",
    "TextRegion",
    "normalize_languages_for_easyocr",
    "normalize_languages_for_tesseract",
    "ocr_reader",
]
