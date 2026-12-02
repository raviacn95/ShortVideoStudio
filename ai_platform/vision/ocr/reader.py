"""Optical Character Recognition (OCR) engine for AI Platform.

Provides unified, resilient text extraction from images and video frames:
- Primary Tesseract OCR integration (via pytesseract or direct CLI subprocess fallback)
- Seamless EasyOCR fallback with lazy reader caching
- Computer-vision based text region proposals (morphological gradient & MSER)
- Robust multi-language code resolution (ISO 639-1 / 639-2 / 639-3)
- Word-level and line-level confidence scoring and threshold filtering
- Precise pixel and normalized bounding boxes / polygon vertices
- OCR result visualization overlay onto images
"""

from __future__ import annotations

import csv
import io
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

import cv2
import numpy as np

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    Image = None  # type: ignore

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False
    pytesseract = None  # type: ignore

try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False
    easyocr = None  # type: ignore

try:
    from ai_platform.common.logging.logger import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Language Mapping Utilities
# ---------------------------------------------------------------------------

# ISO 639-1 / ISO 639-2 / EasyOCR / Tesseract mapping dictionary
LANG_MAP_TO_TESSERACT: Dict[str, str] = {
    "en": "eng", "eng": "eng",
    "es": "spa", "spa": "spa",
    "fr": "fra", "fra": "fra",
    "de": "deu", "deu": "deu",
    "it": "ita", "ita": "ita",
    "pt": "por", "por": "por",
    "ru": "rus", "rus": "rus",
    "zh": "chi_sim", "zh-cn": "chi_sim", "chi_sim": "chi_sim",
    "zh-tw": "chi_tra", "chi_tra": "chi_tra",
    "ja": "jpn", "jpn": "jpn",
    "ko": "kor", "kor": "kor",
    "hi": "hin", "hin": "hin",
    "ar": "ara", "ara": "ara",
    "bn": "ben", "ben": "ben",
    "tr": "tur", "tur": "tur",
    "nl": "nld", "nld": "nld",
    "pl": "pol", "pol": "pol",
    "vi": "vie", "vie": "vie",
    "id": "ind", "ind": "ind",
    "th": "tha", "tha": "tha",
}

LANG_MAP_TO_EASYOCR: Dict[str, str] = {
    "en": "en", "eng": "en",
    "es": "es", "spa": "es",
    "fr": "fr", "fra": "fr",
    "de": "de", "deu": "de",
    "it": "it", "ita": "it",
    "pt": "pt", "por": "pt",
    "ru": "ru", "rus": "ru",
    "zh": "ch_sim", "zh-cn": "ch_sim", "chi_sim": "ch_sim",
    "zh-tw": "ch_tra", "chi_tra": "ch_tra",
    "ja": "ja", "jpn": "ja",
    "ko": "ko", "kor": "ko",
    "hi": "hi", "hin": "hi",
    "ar": "ar", "ara": "ar",
    "bn": "bn", "ben": "bn",
    "tr": "tr", "tur": "tr",
    "nl": "nl", "nld": "nl",
    "pl": "pl", "pol": "pl",
    "vi": "vi", "vie": "vi",
    "id": "id", "ind": "id",
    "th": "th", "tha": "th",
}


def normalize_languages_for_tesseract(langs: Sequence[str]) -> str:
    """Format list of language identifiers into a Tesseract '+' joined string (e.g. 'eng+spa')."""
    resolved = []
    for lang in langs:
        clean = lang.strip().lower()
        tess_code = LANG_MAP_TO_TESSERACT.get(clean, clean)
        if tess_code not in resolved:
            resolved.append(tess_code)
    return "+".join(resolved) if resolved else "eng"


def normalize_languages_for_easyocr(langs: Sequence[str]) -> List[str]:
    """Format list of language identifiers into EasyOCR supported codes."""
    resolved = []
    for lang in langs:
        clean = lang.strip().lower()
        easy_code = LANG_MAP_TO_EASYOCR.get(clean, clean)
        if easy_code not in resolved:
            resolved.append(easy_code)
    return resolved if resolved else ["en"]


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

@dataclass
class BoundingBox:
    """Bounding box coordinate representation."""
    x: int
    y: int
    width: int
    height: int
    image_width: int = 0
    image_height: int = 0

    @property
    def x2(self) -> int:
        return self.x + self.width

    @property
    def y2(self) -> int:
        return self.y + self.height

    @property
    def area(self) -> int:
        return self.width * self.height

    @property
    def center(self) -> Tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    @property
    def normalized(self) -> Tuple[float, float, float, float]:
        """Normalized coordinates (norm_x, norm_y, norm_w, norm_h) in [0.0..1.0]."""
        if self.image_width <= 0 or self.image_height <= 0:
            return (0.0, 0.0, 0.0, 0.0)
        return (
            round(self.x / self.image_width, 4),
            round(self.y / self.image_height, 4),
            round(self.width / self.image_width, 4),
            round(self.height / self.image_height, 4),
        )

    @property
    def polygon(self) -> List[Tuple[int, int]]:
        """Clockwise 4-point polygon [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]."""
        return [
            (self.x, self.y),
            (self.x + self.width, self.y),
            (self.x + self.width, self.y + self.height),
            (self.x, self.y + self.height),
        ]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "normalized": self.normalized,
            "polygon": self.polygon,
        }


@dataclass
class TextBlock:
    """Individual recognized word or line element."""
    text: str
    confidence: float  # [0.0..100.0]
    box: BoundingBox
    line_number: int = 0
    word_number: int = 0
    block_number: int = 0
    paragraph_number: int = 0
    language: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "confidence": round(self.confidence, 2),
            "box": self.box.to_dict(),
            "line_number": self.line_number,
            "word_number": self.word_number,
            "block_number": self.block_number,
            "paragraph_number": self.paragraph_number,
            "language": self.language,
        }


@dataclass
class TextRegion:
    """Candidate text region proposed by morphological or MSER analysis."""
    box: BoundingBox
    confidence: float = 1.0
    aspect_ratio: float = 0.0
    area: float = 0.0
    method: str = "morphology"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "box": self.box.to_dict(),
            "confidence": round(self.confidence, 2),
            "aspect_ratio": round(self.aspect_ratio, 3),
            "area": round(self.area, 1),
            "method": self.method,
        }


@dataclass
class OCRResult:
    """Comprehensive result envelope for OCR operations."""
    full_text: str
    blocks: List[TextBlock]
    regions: List[TextRegion]
    engine_used: str  # 'tesseract', 'easyocr', 'tesseract_cli', or 'region_heuristic'
    languages: List[str]
    mean_confidence: float
    word_count: int
    image_size: Tuple[int, int]  # (width, height)
    success: bool
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "full_text": self.full_text,
            "blocks": [b.to_dict() for b in self.blocks],
            "regions": [r.to_dict() for r in self.regions],
            "engine_used": self.engine_used,
            "languages": self.languages,
            "mean_confidence": round(self.mean_confidence, 2),
            "word_count": self.word_count,
            "image_size": self.image_size,
            "success": self.success,
            "error_message": self.error_message,
        }


# ---------------------------------------------------------------------------
# OCR Reader Implementation
# ---------------------------------------------------------------------------

class OCRReader:
    """Unified OCR engine supporting Tesseract, EasyOCR fallback, and CV region proposals."""

    def __init__(self, tesseract_cmd: Optional[str] = None) -> None:
        self.tesseract_cmd = self._find_tesseract_binary(tesseract_cmd)
        if self.tesseract_cmd and PYTESSERACT_AVAILABLE:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_cmd

        # EasyOCR reader cache by tuple of languages
        self._easyocr_readers: Dict[Tuple[str, ...], Any] = {}

    @staticmethod
    def _find_tesseract_binary(custom_path: Optional[str] = None) -> Optional[str]:
        """Locate Tesseract executable on Windows or POSIX environments."""
        if custom_path and Path(custom_path).is_file():
            return custom_path

        env_path = os.environ.get("TESSERACT_PATH")
        if env_path and Path(env_path).is_file():
            return env_path

        # Check standard PATH
        which_path = shutil.which("tesseract")
        if which_path:
            return which_path

        # Standard Windows installation candidates
        windows_candidates = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
            os.path.expandvars(r"%USERPROFILE%\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
        ]
        for candidate in windows_candidates:
            if Path(candidate).is_file():
                return candidate

        return None

    @classmethod
    def is_tesseract_available(cls) -> bool:
        """Check if Tesseract library or CLI binary is accessible."""
        if PYTESSERACT_AVAILABLE:
            try:
                ver = pytesseract.get_tesseract_version()
                return ver is not None
            except Exception:
                pass
        return cls._find_tesseract_binary() is not None

    @classmethod
    def is_easyocr_available(cls) -> bool:
        """Check if EasyOCR package is installed."""
        return EASYOCR_AVAILABLE

    # -----------------------------------------------------------------------
    # Image Preprocessing for OCR
    # -----------------------------------------------------------------------

    @staticmethod
    def preprocess_image(
        image: np.ndarray,
        binarize: bool = True,
        adaptive: bool = True,
        denoise: bool = True,
        scale_factor: float = 1.0,
    ) -> np.ndarray:
        """Preprocess image to maximize OCR text recognition accuracy.

        Args:
            image: BGR or Grayscale input image.
            binarize: Apply Otsu or adaptive thresholding.
            adaptive: If True, uses adaptive Gaussian thresholding; else Otsu.
            denoise: Apply mild median/bilateral smoothing to remove salt-and-pepper noise.
            scale_factor: Scale factor (upscaling small text improves recognition).
        """
        # Convert to Grayscale
        if image.ndim == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Rescale if requested
        if scale_factor != 1.0 and scale_factor > 0:
            new_w = int(round(gray.shape[1] * scale_factor))
            new_h = int(round(gray.shape[0] * scale_factor))
            gray = cv2.resize(gray, (new_w, new_h), interpolation=cv2.INTER_CUBIC)

        # Contrast enhancement using CLAHE
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)

        if denoise:
            enhanced = cv2.medianBlur(enhanced, 3)

        if not binarize:
            return enhanced

        if adaptive:
            # Adaptive Gaussian thresholding
            thresh = cv2.adaptiveThreshold(
                enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 15, 8
            )
        else:
            # Otsu thresholding
            _, thresh = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        return thresh

    # -----------------------------------------------------------------------
    # Text Region Detection (OpenCV Morphological & MSER)
    # -----------------------------------------------------------------------

    @staticmethod
    def detect_text_regions(
        image: np.ndarray,
        method: str = "morphology",
        min_area: float = 80.0,
        max_area_ratio: float = 0.85,
    ) -> List[TextRegion]:
        """Detect candidate text bounding regions using morphological operations or MSER.

        Args:
            image: Input image (BGR or Gray).
            method: 'morphology' or 'mser'.
            min_area: Minimum bounding box area in pixels.
            max_area_ratio: Maximum area fraction to discard whole-frame detections.

        Returns:
            List of TextRegion objects sorted by vertical reading order (top-to-bottom).
        """
        h, w = image.shape[:2]
        total_area = float(w * h)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image

        regions: List[TextRegion] = []

        if method.lower() == "mser":
            # Maximally Stable Extremal Regions
            mser = cv2.MSER_create()
            regions_pts, bboxes = mser.detectRegions(gray)
            for box in bboxes:
                bx, by, bw, bh = int(box[0]), int(box[1]), int(box[2]), int(box[3])
                area = float(bw * bh)
                if area < min_area or (area / total_area) > max_area_ratio:
                    continue
                aspect = float(bw) / float(bh) if bh > 0 else 0.0
                regions.append(
                    TextRegion(
                        box=BoundingBox(bx, by, bw, bh, image_width=w, image_height=h),
                        confidence=0.85,
                        aspect_ratio=aspect,
                        area=area,
                        method="mser",
                    )
                )
        else:
            # Morphological Gradient approach (Sobel X + horizontal rectangular closing)
            sobel = cv2.Sobel(gray, cv2.CV_8U, 1, 0, ksize=3)
            _, thresh = cv2.threshold(sobel, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

            # Horizontal kernel to group adjacent characters into words and lines
            kernel_w = max(9, int(round(w * 0.02)))
            kernel_h = max(3, int(round(h * 0.005)))
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_w, kernel_h))
            closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

            contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in contours:
                bx, by, bw, bh = cv2.boundingRect(c)
                area = float(bw * bh)
                if area < min_area or (area / total_area) > max_area_ratio:
                    continue
                aspect = float(bw) / float(bh) if bh > 0 else 0.0
                # Filter out pure vertical lines or extremely non-text shapes
                if bh < 6 or bw < 10:
                    continue

                regions.append(
                    TextRegion(
                        box=BoundingBox(bx, by, bw, bh, image_width=w, image_height=h),
                        confidence=0.9,
                        aspect_ratio=aspect,
                        area=area,
                        method="morphology",
                    )
                )

        # Sort reading order: primarily by Y (top to bottom), secondarily by X (left to right)
        regions.sort(key=lambda r: (r.box.y // 20, r.box.x))
        return regions

    # -----------------------------------------------------------------------
    # Tesseract OCR Integration
    # -----------------------------------------------------------------------

    def _read_with_pytesseract(
        self,
        image: np.ndarray,
        languages: Sequence[str],
        psm: int = 3,
        oem: int = 3,
        min_confidence: float = 0.0,
    ) -> OCRResult:
        """Execute OCR via pytesseract wrapper with TSV data extraction."""
        h, w = image.shape[:2]
        lang_str = normalize_languages_for_tesseract(languages)
        config = f"--psm {psm} --oem {oem}"

        # Get full TSV structure
        rgb_img = cv2.cvtColor(image, cv2.COLOR_BGR2RGB) if image.ndim == 3 else image
        data_str = pytesseract.image_to_data(rgb_img, lang=lang_str, config=config, output_type=pytesseract.Output.STRING)

        blocks: List[TextBlock] = []
        conf_sum = 0.0
        conf_count = 0
        reader = csv.reader(io.StringIO(data_str), delimiter="\t")
        header = next(reader, None)

        full_text_lines: List[str] = []
        current_line_words: List[str] = []
        last_line_num = -1

        for row in reader:
            if len(row) < 12:
                continue
            text = row[11].strip()
            conf_val = float(row[10])

            # -1 indicates structural boundaries (page, block, paragraph, line headers)
            if conf_val < 0 or not text:
                continue

            if conf_val < min_confidence:
                continue

            bx = int(row[6])
            by = int(row[7])
            bw = int(row[8])
            bh = int(row[9])
            line_num = int(row[4])
            word_num = int(row[5])
            block_num = int(row[2])
            par_num = int(row[3])

            block = TextBlock(
                text=text,
                confidence=round(conf_val, 2),
                box=BoundingBox(bx, by, bw, bh, image_width=w, image_height=h),
                line_number=line_num,
                word_number=word_num,
                block_number=block_num,
                paragraph_number=par_num,
                language=lang_str,
            )
            blocks.append(block)
            conf_sum += conf_val
            conf_count += 1

            if last_line_num != -1 and line_num != last_line_num:
                if current_line_words:
                    full_text_lines.append(" ".join(current_line_words))
                    current_line_words = []
            current_line_words.append(text)
            last_line_num = line_num

        if current_line_words:
            full_text_lines.append(" ".join(current_line_words))

        full_text = "\n".join(full_text_lines)
        mean_conf = round(conf_sum / max(1, conf_count), 2)

        return OCRResult(
            full_text=full_text,
            blocks=blocks,
            regions=[],
            engine_used="tesseract",
            languages=list(languages),
            mean_confidence=mean_conf,
            word_count=len(blocks),
            image_size=(w, h),
            success=True,
        )

    def _read_with_tesseract_cli(
        self,
        image: np.ndarray,
        languages: Sequence[str],
        psm: int = 3,
        oem: int = 3,
        min_confidence: float = 0.0,
    ) -> OCRResult:
        """Execute OCR directly via tesseract binary subprocess when pytesseract is absent."""
        if not self.tesseract_cmd:
            raise FileNotFoundError("Tesseract binary not located")

        h, w = image.shape[:2]
        lang_str = normalize_languages_for_tesseract(languages)

        # Encode image to PNG buffer
        success, enc = cv2.imencode(".png", image)
        if not success:
            raise ValueError("Failed to encode image for Tesseract CLI")

        cmd = [
            self.tesseract_cmd,
            "stdin",
            "stdout",
            "-l",
            lang_str,
            "--psm",
            str(psm),
            "--oem",
            str(oem),
            "tsv",
        ]

        proc = subprocess.run(
            cmd,
            input=enc.tobytes(),
            capture_output=True,
            check=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        tsv_data = proc.stdout
        blocks: List[TextBlock] = []
        conf_sum = 0.0
        conf_count = 0
        reader = csv.reader(io.StringIO(tsv_data), delimiter="\t")
        header = next(reader, None)

        full_text_lines: List[str] = []
        current_line_words: List[str] = []
        last_line_num = -1

        for row in reader:
            if len(row) < 12:
                continue
            text = row[11].strip()
            try:
                conf_val = float(row[10])
            except ValueError:
                continue

            if conf_val < 0 or not text:
                continue

            if conf_val < min_confidence:
                continue

            bx = int(row[6])
            by = int(row[7])
            bw = int(row[8])
            bh = int(row[9])
            line_num = int(row[4])
            word_num = int(row[5])
            block_num = int(row[2])
            par_num = int(row[3])

            block = TextBlock(
                text=text,
                confidence=round(conf_val, 2),
                box=BoundingBox(bx, by, bw, bh, image_width=w, image_height=h),
                line_number=line_num,
                word_number=word_num,
                block_number=block_num,
                paragraph_number=par_num,
                language=lang_str,
            )
            blocks.append(block)
            conf_sum += conf_val
            conf_count += 1

            if last_line_num != -1 and line_num != last_line_num:
                if current_line_words:
                    full_text_lines.append(" ".join(current_line_words))
                    current_line_words = []
            current_line_words.append(text)
            last_line_num = line_num

        if current_line_words:
            full_text_lines.append(" ".join(current_line_words))

        full_text = "\n".join(full_text_lines)
        mean_conf = round(conf_sum / max(1, conf_count), 2)

        return OCRResult(
            full_text=full_text,
            blocks=blocks,
            regions=[],
            engine_used="tesseract_cli",
            languages=list(languages),
            mean_confidence=mean_conf,
            word_count=len(blocks),
            image_size=(w, h),
            success=True,
        )

    # -----------------------------------------------------------------------
    # EasyOCR Fallback Engine
    # -----------------------------------------------------------------------

    def _get_easyocr_reader(self, languages: Sequence[str]) -> Any:
        """Get or lazily instantiate an EasyOCR Reader instance cached by language keys."""
        if not EASYOCR_AVAILABLE:
            raise ImportError("EasyOCR is not installed")

        norm_langs = tuple(normalize_languages_for_easyocr(languages))
        if norm_langs not in self._easyocr_readers:
            logger.info(f"Initializing EasyOCR reader for languages: {norm_langs}")
            self._easyocr_readers[norm_langs] = easyocr.Reader(list(norm_langs), gpu=False)
        return self._easyocr_readers[norm_langs]

    def _read_with_easyocr(
        self,
        image: np.ndarray,
        languages: Sequence[str],
        min_confidence: float = 0.0,
    ) -> OCRResult:
        """Execute OCR using EasyOCR fallback."""
        reader = self._get_easyocr_reader(languages)
        h, w = image.shape[:2]

        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB) if image.ndim == 3 else image
        results = reader.readtext(rgb)

        blocks: List[TextBlock] = []
        conf_sum = 0.0
        conf_count = 0
        full_text_parts: List[str] = []

        for idx, item in enumerate(results):
            # item is (polygon_points, text, confidence)
            poly, text, conf = item
            conf_100 = float(conf * 100.0)
            if conf_100 < min_confidence or not text.strip():
                continue

            pts = np.array(poly, dtype=np.int32)
            bx, by, bw, bh = cv2.boundingRect(pts)

            block = TextBlock(
                text=text.strip(),
                confidence=round(conf_100, 2),
                box=BoundingBox(bx, by, bw, bh, image_width=w, image_height=h),
                line_number=idx,
                word_number=idx,
                language=",".join(languages),
            )
            blocks.append(block)
            conf_sum += conf_100
            conf_count += 1
            full_text_parts.append(text.strip())

        full_text = "\n".join(full_text_parts)
        mean_conf = round(conf_sum / max(1, conf_count), 2)

        return OCRResult(
            full_text=full_text,
            blocks=blocks,
            regions=[],
            engine_used="easyocr",
            languages=list(languages),
            mean_confidence=mean_conf,
            word_count=len(blocks),
            image_size=(w, h),
            success=True,
        )

    # -----------------------------------------------------------------------
    # Unified Public API
    # -----------------------------------------------------------------------

    def read_text(
        self,
        image: Union[np.ndarray, str, Path, bytes, Any],
        languages: Union[str, Sequence[str]] = "en",
        engine: str = "auto",
        preprocess: bool = True,
        min_confidence: float = 0.0,
        detect_regions: bool = True,
        psm: int = 3,
        oem: int = 3,
    ) -> OCRResult:
        """Extract text, bounding boxes, and confidence scores from an image.

        Args:
            image: Image array (BGR/Gray), file path, raw bytes, or PIL Image.
            languages: Language code or sequence of language codes (e.g. 'en', ['en', 'es']).
            engine: 'auto', 'tesseract', 'easyocr', or 'regions_only'.
            preprocess: If True, applies CLAHE and adaptive thresholding prior to OCR.
            min_confidence: Minimum word confidence threshold [0..100].
            detect_regions: Whether to also compute candidate morphological text regions.
            psm: Tesseract Page Segmentation Mode (default: 3).
            oem: Tesseract OCR Engine Mode (default: 3).

        Returns:
            OCRResult object with text, bounding boxes, regions, and confidence scores.
        """
        # Resolve source image into numpy array
        if isinstance(image, (str, Path, bytes)) or (PIL_AVAILABLE and isinstance(image, Image.Image)):
            from ai_platform.vision.opencv.processor import opencv_processor
            img_arr = opencv_processor.load_image(image)
        elif isinstance(image, np.ndarray):
            img_arr = image
        else:
            raise TypeError(f"Unsupported image type: {type(image)}")

        h, w = img_arr.shape[:2]
        if isinstance(languages, str):
            langs = [languages]
        else:
            langs = list(languages)

        # Precompute candidate text regions if requested
        regions: List[TextRegion] = []
        if detect_regions:
            try:
                regions = self.detect_text_regions(img_arr)
            except Exception as e:
                logger.debug(f"Text region detection skipped: {e}")

        if engine.lower() == "regions_only":
            return OCRResult(
                full_text="",
                blocks=[],
                regions=regions,
                engine_used="region_heuristic",
                languages=langs,
                mean_confidence=0.0,
                word_count=0,
                image_size=(w, h),
                success=True,
            )

        processed_img = self.preprocess_image(img_arr) if preprocess else img_arr

        # Strategy 1: Attempt Tesseract if requested or auto
        if engine.lower() in ("auto", "tesseract"):
            if PYTESSERACT_AVAILABLE:
                try:
                    res = self._read_with_pytesseract(
                        processed_img, langs, psm=psm, oem=oem, min_confidence=min_confidence
                    )
                    res.regions = regions
                    return res
                except Exception as e:
                    logger.warning(f"pytesseract failed: {e}. Trying CLI fallback...")

            if self.tesseract_cmd:
                try:
                    res = self._read_with_tesseract_cli(
                        processed_img, langs, psm=psm, oem=oem, min_confidence=min_confidence
                    )
                    res.regions = regions
                    return res
                except Exception as e:
                    logger.warning(f"Tesseract CLI failed: {e}. Trying EasyOCR...")

        # Strategy 2: Attempt EasyOCR fallback
        if engine.lower() in ("auto", "easyocr") and EASYOCR_AVAILABLE:
            try:
                res = self._read_with_easyocr(processed_img, langs, min_confidence=min_confidence)
                res.regions = regions
                return res
            except Exception as e:
                logger.error(f"EasyOCR failed: {e}")
                if engine.lower() == "easyocr":
                    return OCRResult(
                        full_text="",
                        blocks=[],
                        regions=regions,
                        engine_used="easyocr",
                        languages=langs,
                        mean_confidence=0.0,
                        word_count=0,
                        image_size=(w, h),
                        success=False,
                        error_message=str(e),
                    )

        # Strategy 3: Graceful fallback when no OCR binary/package is active
        # Returns candidate text regions detected by computer vision heuristics
        msg = (
            "Neither Tesseract nor EasyOCR is installed/available. "
            "Returned candidate text bounding regions detected via computer vision morphological gradients."
        )
        logger.info(msg)
        return OCRResult(
            full_text="",
            blocks=[],
            regions=regions,
            engine_used="region_heuristic",
            languages=langs,
            mean_confidence=0.0,
            word_count=0,
            image_size=(w, h),
            success=True,
            error_message=msg,
        )

    # -----------------------------------------------------------------------
    # Visualizer
    # -----------------------------------------------------------------------

    @staticmethod
    def draw_results(
        image: np.ndarray,
        result: OCRResult,
        draw_boxes: bool = True,
        draw_labels: bool = True,
        draw_regions: bool = False,
        box_color: Tuple[int, int, int] = (0, 255, 0),
        text_color: Tuple[int, int, int] = (255, 255, 255),
        font_scale: float = 0.5,
        thickness: int = 2,
    ) -> np.ndarray:
        """Render OCR bounding boxes and recognized text labels onto an image copy.

        Args:
            image: Base BGR image.
            result: OCRResult containing blocks and regions.
            draw_boxes: Draw bounding box rectangles around recognized words.
            draw_labels: Draw recognized text and confidence percentage above boxes.
            draw_regions: Draw candidate text regions in orange.
            box_color: BGR color for word boxes.
            text_color: BGR color for text labels.
            font_scale: OpenCV font scale.
            thickness: Line thickness.

        Returns:
            Rendered image copy.
        """
        canvas = image.copy()
        if canvas.ndim == 2:
            canvas = cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)

        # Draw candidate regions if requested
        if draw_regions and result.regions:
            for r in result.regions:
                b = r.box
                cv2.rectangle(canvas, (b.x, b.y), (b.x2, b.y2), (0, 140, 255), 1)

        # Draw recognized blocks
        if draw_boxes:
            for b in result.blocks:
                box = b.box
                cv2.rectangle(canvas, (box.x, box.y), (box.x2, box.y2), box_color, thickness)

                if draw_labels and b.text:
                    label = f"{b.text} ({int(b.confidence)}%)"
                    (lw, lh), baseline = cv2.getTextSize(
                        label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1
                    )
                    # Background pill for readability
                    bg_y1 = max(0, box.y - lh - 4)
                    bg_y2 = box.y
                    cv2.rectangle(
                        canvas,
                        (box.x, bg_y1),
                        (box.x + lw + 4, bg_y2),
                        box_color,
                        -1,
                    )
                    cv2.putText(
                        canvas,
                        label,
                        (box.x + 2, max(lh + 2, box.y - 2)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        font_scale,
                        (0, 0, 0),
                        1,
                        cv2.LINE_AA,
                    )

        return canvas


# Global default reader instance
ocr_reader = OCRReader()
