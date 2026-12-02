"""OpenCV image and video processing engine for AI Platform.

Provides high-performance computer vision operations:
- Image quality assessment (Shannon entropy, sharpness/blur, brightness, contrast, edge density)
- Resize and aspect-ratio cropping (letterbox, smart crop, 9:16, 16:9, 1:1, 4:5, 21:9)
- Color conversions, white balance (Gray World, White Patch), CLAHE, gamma, saturation
- 1D/3D histograms, equalization, and histogram comparisons (Bhattacharyya, Correlation, etc.)
- Multi-scale template matching with Non-Maximum Suppression (NMS)
- Contour detection, polygon approximation, and geometric feature analysis
- Video frame extraction, video metadata parsing, and keyframe/scene change detection
- Motion detection via frame differencing, background subtraction (MOG2/KNN), and optical flow
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Sequence, Tuple, Union

import cv2
import numpy as np

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    Image = None  # type: ignore

try:
    from ai_platform.common.logging.logger import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

@dataclass
class ImageQualityMetrics:
    """Comprehensive image quality assessment metrics."""
    entropy: float
    sharpness: float  # Laplacian variance (higher = sharper)
    sharpness_tenengrad: float  # Tenengrad gradient energy
    brightness_mean: float  # Grayscale mean [0..255]
    brightness_perceived: float  # Rec. 709 luminance [0..255]
    contrast_rms: float  # Standard deviation of luminance
    edge_density: float  # Fraction of edge pixels [0..1]
    edge_count: int  # Absolute count of edge pixels
    is_blurry: bool
    is_underexposed: bool
    is_overexposed: bool
    overall_score: float  # 0.0 - 100.0 quality heuristic score


@dataclass
class ContourInfo:
    """Geometric and spatial properties of an extracted contour."""
    contour: np.ndarray
    area: float
    perimeter: float
    bounding_box: Tuple[int, int, int, int]  # (x, y, w, h)
    aspect_ratio: float  # w / h
    extent: float  # area / (w * h)
    solidity: float  # area / convex_hull_area
    centroid: Tuple[int, int]  # (cx, cy)
    is_convex: bool
    min_area_rect: Tuple[Tuple[float, float], Tuple[float, float], float]  # ((cx, cy), (w, h), angle)
    enclosing_circle: Tuple[Tuple[float, float], float]  # ((cx, cy), radius)
    approx_polygon: np.ndarray


@dataclass
class TemplateMatchResult:
    """Result of a template match detection."""
    box: Tuple[int, int, int, int]  # (x, y, w, h)
    confidence: float  # Match score [0..1]
    scale: float  # Image or template scale used
    center: Tuple[int, int]  # (cx, cy)


@dataclass
class MotionDetectionResult:
    """Motion analysis outcome between frames."""
    motion_score: float  # Normalized motion magnitude [0..1]
    motion_detected: bool
    bounding_boxes: List[Tuple[int, int, int, int]]  # Active motion bounding boxes (x, y, w, h)
    motion_mask: Optional[np.ndarray] = None  # Binary mask of detected motion
    direction_vector: Tuple[float, float] = (0.0, 0.0)  # (mean_dx, mean_dy)
    moving_area_ratio: float = 0.0  # Fraction of frame area with motion


@dataclass
class VideoMetadata:
    """Video stream header and container metadata."""
    fps: float
    frame_count: int
    width: int
    height: int
    duration_seconds: float
    aspect_ratio: str  # e.g. "9:16", "16:9"
    codec: str


@dataclass
class KeyframeInfo:
    """Detected keyframe representing a shot or visual transition."""
    frame_index: int
    timestamp_sec: float
    difference_score: float
    frame: Optional[np.ndarray] = None


# ---------------------------------------------------------------------------
# Core OpenCVProcessor Implementation
# ---------------------------------------------------------------------------

class OpenCVProcessor:
    """Enterprise-grade OpenCV processing engine for images and video streams."""

    # Common short-video aspect ratio definitions (width / height)
    ASPECT_RATIOS: Dict[str, float] = {
        "9:16": 9.0 / 16.0,   # TikTok, YouTube Shorts, IG Reels (1080x1920)
        "16:9": 16.0 / 9.0,   # Standard widescreen (1920x1080)
        "1:1": 1.0 / 1.0,     # Square (1080x1080)
        "4:5": 4.0 / 5.0,     # Instagram portrait (1080x1350)
        "21:9": 21.0 / 9.0,   # Ultrawide cinematic
    }

    # -----------------------------------------------------------------------
    # I/O and Type Conversions
    # -----------------------------------------------------------------------

    @staticmethod
    def load_image(source: Union[str, Path, bytes, np.ndarray, Any]) -> np.ndarray:
        """Load an image from filepath, raw bytes, numpy array, or PIL Image into BGR numpy array.

        Args:
            source: File path, bytes buffer, numpy ndarray, or PIL.Image.

        Returns:
            np.ndarray in BGR color format.
        """
        if isinstance(source, np.ndarray):
            if source.ndim == 2:
                return cv2.cvtColor(source, cv2.COLOR_GRAY2BGR)
            elif source.ndim == 3:
                if source.shape[2] == 4:
                    return cv2.cvtColor(source, cv2.COLOR_BGRA2BGR)
                return source
            raise ValueError(f"Unsupported numpy image shape: {source.shape}")

        if PIL_AVAILABLE and isinstance(source, Image.Image):
            rgb_arr = np.array(source)
            if rgb_arr.ndim == 2:
                return cv2.cvtColor(rgb_arr, cv2.COLOR_GRAY2BGR)
            elif rgb_arr.shape[2] == 4:
                return cv2.cvtColor(rgb_arr, cv2.COLOR_RGBA2BGR)
            return cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2BGR)

        if isinstance(source, bytes):
            nparr = np.frombuffer(source, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                raise ValueError("Failed to decode image from bytes")
            return img

        # Path-like or string
        path_str = str(source)
        if not Path(path_str).is_file():
            raise FileNotFoundError(f"Image file not found: {path_str}")

        # Note: on Windows, cv2.imdecode is used to support non-ASCII paths
        try:
            with open(path_str, "rb") as f:
                data = f.read()
            nparr = np.frombuffer(data, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is not None:
                return img
        except Exception as e:
            logger.debug(f"Direct buffer read failed, falling back to imread: {e}")

        img = cv2.imread(path_str, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Could not read image from {path_str}")
        return img

    @staticmethod
    def save_image(
        image: np.ndarray,
        output_path: Union[str, Path],
        quality: int = 95,
    ) -> bool:
        """Save a BGR numpy array to disk with format-specific compression quality.

        Args:
            image: BGR numpy ndarray.
            output_path: Target file path.
            quality: JPEG quality [1..100] or PNG compression level [0..9].

        Returns:
            bool indicating success.
        """
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        ext = path.suffix.lower()

        params = []
        if ext in (".jpg", ".jpeg"):
            params = [cv2.IMWRITE_JPEG_QUALITY, max(1, min(100, quality))]
        elif ext == ".png":
            png_comp = int(round((100 - quality) / 10.0))
            params = [cv2.IMWRITE_PNG_COMPRESSION, max(0, min(9, png_comp))]
        elif ext == ".webp":
            params = [cv2.IMWRITE_WEBP_QUALITY, max(1, min(100, quality))]

        # Use imencode for cross-platform Unicode path safety
        try:
            success, encoded = cv2.imencode(ext if ext else ".jpg", image, params)
            if success:
                path.write_bytes(encoded.tobytes())
                return True
        except Exception as e:
            logger.warning(f"imencode save failed, trying cv2.imwrite: {e}")

        return bool(cv2.imwrite(str(path), image, params))

    @staticmethod
    def to_pil(image: np.ndarray) -> Any:
        """Convert BGR OpenCV image to PIL Image."""
        if not PIL_AVAILABLE:
            raise ImportError("Pillow is required for to_pil conversion")
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb)

    @staticmethod
    def to_bytes(image: np.ndarray, format: str = ".jpg", quality: int = 95) -> bytes:
        """Encode OpenCV image to raw bytes."""
        if not format.startswith("."):
            format = f".{format}"
        params = []
        if format.lower() in (".jpg", ".jpeg"):
            params = [cv2.IMWRITE_JPEG_QUALITY, quality]
        elif format.lower() == ".png":
            params = [cv2.IMWRITE_PNG_COMPRESSION, 3]
        success, buffer = cv2.imencode(format, image, params)
        if not success:
            raise ValueError(f"Failed to encode image to {format}")
        return buffer.tobytes()

    # -----------------------------------------------------------------------
    # Image Quality Assessment
    # -----------------------------------------------------------------------

    @staticmethod
    def calculate_entropy(image: np.ndarray) -> float:
        """Calculate Shannon entropy (information density) in bits per pixel.

        Higher entropy indicates rich detail/textures; very low indicates flat/blank image.
        """
        if image.ndim == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image

        hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
        total_pixels = gray.size
        if total_pixels == 0:
            return 0.0

        prob = hist.flatten() / float(total_pixels)
        # Filter zero probabilities to avoid log2(0)
        prob = prob[prob > 0]
        entropy = -float(np.sum(prob * np.log2(prob)))
        return round(entropy, 4)

    @staticmethod
    def calculate_sharpness(image: np.ndarray, method: str = "laplacian") -> float:
        """Calculate image sharpness / focus measure.

        Args:
            image: Input image (BGR or Gray).
            method: 'laplacian' (variance of Laplacian) or 'tenengrad' (Sobel energy).

        Returns:
            Sharpness metric (higher value indicates sharper image).
        """
        if image.ndim == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image

        if method.lower() == "tenengrad":
            gx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
            gy = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
            tenengrad = float(np.mean(gx ** 2 + gy ** 2))
            return round(tenengrad, 2)

        # Default: Laplacian variance
        lap = cv2.Laplacian(gray, cv2.CV_64F, ksize=3)
        var = float(lap.var())
        return round(var, 2)

    @staticmethod
    def calculate_brightness(image: np.ndarray) -> Dict[str, float]:
        """Compute mean luminance, perceived Rec. 709 luminance, and RMS contrast."""
        if image.ndim == 3:
            # Perceived luminance using BT.709 coefficients: 0.2126 R + 0.7152 G + 0.0722 B
            b = image[:, :, 0].astype(np.float64)
            g = image[:, :, 1].astype(np.float64)
            r = image[:, :, 2].astype(np.float64)
            perceived_lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            mean_perceived = float(np.mean(perceived_lum))
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
            mean_perceived = float(np.mean(gray))

        mean_lum = float(np.mean(gray))
        rms_contrast = float(np.std(gray))

        return {
            "mean": round(mean_lum, 2),
            "perceived": round(mean_perceived, 2),
            "rms_contrast": round(rms_contrast, 2),
        }

    @staticmethod
    def calculate_edges(
        image: np.ndarray,
        low_threshold: int = 50,
        high_threshold: int = 150,
    ) -> Dict[str, Any]:
        """Compute Canny edge density and Sobel edge energy."""
        if image.ndim == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image

        blurred = cv2.GaussianBlur(gray, (3, 3), 0)
        edges = cv2.Canny(blurred, low_threshold, high_threshold)

        edge_pixels = int(np.count_nonzero(edges))
        total_pixels = gray.size
        density = float(edge_pixels / total_pixels) if total_pixels > 0 else 0.0

        # Sobel mean magnitude
        sobel_x = cv2.Sobel(blurred, cv2.CV_64F, 1, 0, ksize=3)
        sobel_y = cv2.Sobel(blurred, cv2.CV_64F, 0, 1, ksize=3)
        magnitude = np.sqrt(sobel_x ** 2 + sobel_y ** 2)
        mean_magnitude = float(np.mean(magnitude))

        return {
            "edge_density": round(density, 4),
            "edge_count": edge_pixels,
            "sobel_magnitude": round(mean_magnitude, 2),
            "edge_mask": edges,
        }

    @classmethod
    def assess_quality(
        cls,
        image: np.ndarray,
        blur_threshold: float = 100.0,
        dark_threshold: float = 40.0,
        bright_threshold: float = 220.0,
    ) -> ImageQualityMetrics:
        """Perform comprehensive image quality evaluation.

        Args:
            image: BGR or Grayscale input image.
            blur_threshold: Laplacian variance cutoff below which image is blurry.
            dark_threshold: Mean luminance below which image is underexposed.
            bright_threshold: Mean luminance above which image is overexposed.

        Returns:
            ImageQualityMetrics dataclass.
        """
        entropy = cls.calculate_entropy(image)
        lap_sharpness = cls.calculate_sharpness(image, method="laplacian")
        tenengrad = cls.calculate_sharpness(image, method="tenengrad")
        brightness = cls.calculate_brightness(image)
        edges = cls.calculate_edges(image)

        is_blurry = lap_sharpness < blur_threshold
        is_underexposed = brightness["perceived"] < dark_threshold
        is_overexposed = brightness["perceived"] > bright_threshold

        # Composite score heuristic [0..100]
        # 1. Sharpness component (capped at 400 var -> 35 points)
        sharp_score = min(35.0, (lap_sharpness / 400.0) * 35.0)
        # 2. Entropy component (max ~7.5 bits -> 25 points)
        entropy_score = min(25.0, (entropy / 7.5) * 25.0)
        # 3. Brightness & contrast balance (25 points)
        # Optimal brightness ~120-140; contrast ~50-80
        lum_diff = abs(brightness["perceived"] - 128.0)
        lum_score = max(0.0, 15.0 - (lum_diff / 128.0) * 15.0)
        contrast_score = min(10.0, (brightness["rms_contrast"] / 64.0) * 10.0)
        # 4. Edge richness component (15 points)
        edge_score = min(15.0, (edges["edge_density"] / 0.12) * 15.0)

        raw_score = sharp_score + entropy_score + lum_score + contrast_score + edge_score
        # Penalize severe blur or bad exposure
        if is_blurry:
            raw_score *= 0.65
        if is_underexposed or is_overexposed:
            raw_score *= 0.75

        overall_score = round(max(0.0, min(100.0, raw_score)), 1)

        return ImageQualityMetrics(
            entropy=entropy,
            sharpness=lap_sharpness,
            sharpness_tenengrad=tenengrad,
            brightness_mean=brightness["mean"],
            brightness_perceived=brightness["perceived"],
            contrast_rms=brightness["rms_contrast"],
            edge_density=edges["edge_density"],
            edge_count=edges["edge_count"],
            is_blurry=is_blurry,
            is_underexposed=is_underexposed,
            is_overexposed=is_overexposed,
            overall_score=overall_score,
        )

    # -----------------------------------------------------------------------
    # Resize, Crop & Short-Video Aspect Ratio Adapters
    # -----------------------------------------------------------------------

    @staticmethod
    def resize(
        image: np.ndarray,
        width: Optional[int] = None,
        height: Optional[int] = None,
        max_size: Optional[int] = None,
        interpolation: Optional[int] = None,
    ) -> np.ndarray:
        """Resize image by width, height, or max dimension while preserving aspect ratio if single dim provided."""
        h, w = image.shape[:2]
        if w == 0 or h == 0:
            return image

        if max_size is not None and max_size > 0:
            if max(w, h) > max_size:
                scale = float(max_size) / float(max(w, h))
                width = int(round(w * scale))
                height = int(round(h * scale))
            else:
                return image.copy()
        elif width is not None and height is None:
            scale = float(width) / float(w)
            height = int(round(h * scale))
        elif height is not None and width is None:
            scale = float(height) / float(h)
            width = int(round(w * scale))
        elif width is None and height is None:
            return image.copy()

        width = max(1, int(width or w))
        height = max(1, int(height or h))

        if interpolation is None:
            # INTER_AREA for downsizing, INTER_CUBIC / INTER_LANCZOS4 for upsizing
            if width < w or height < h:
                interpolation = cv2.INTER_AREA
            else:
                interpolation = cv2.INTER_CUBIC

        return cv2.resize(image, (width, height), interpolation=interpolation)

    @staticmethod
    def resize_letterbox(
        image: np.ndarray,
        target_width: int,
        target_height: int,
        pad_color: Tuple[int, int, int] = (0, 0, 0),
    ) -> Tuple[np.ndarray, Tuple[int, int, int, int]]:
        """Resize image to fit within target dimensions, padding borders (letterbox/pillarbox).

        Returns:
            Tuple of (padded_image, (pad_left, pad_top, pad_right, pad_bottom)).
        """
        h, w = image.shape[:2]
        scale = min(target_width / w, target_height / h)
        new_w = int(round(w * scale))
        new_h = int(round(h * scale))

        interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        resized = cv2.resize(image, (new_w, new_h), interpolation=interp)

        pad_w = target_width - new_w
        pad_h = target_height - new_h
        pad_left = pad_w // 2
        pad_right = pad_w - pad_left
        pad_top = pad_h // 2
        pad_bottom = pad_h - pad_top

        padded = cv2.copyMakeBorder(
            resized,
            pad_top,
            pad_bottom,
            pad_left,
            pad_right,
            cv2.BORDER_CONSTANT,
            value=pad_color,
        )
        return padded, (pad_left, pad_top, pad_right, pad_bottom)

    @staticmethod
    def crop(image: np.ndarray, x: int, y: int, width: int, height: int) -> np.ndarray:
        """Safely crop bounding box from image with boundary clamping."""
        h, w = image.shape[:2]
        x1 = max(0, min(w - 1, x))
        y1 = max(0, min(h - 1, y))
        x2 = max(x1 + 1, min(w, x + width))
        y2 = max(y1 + 1, min(h, y + height))
        return image[y1:y2, x1:x2].copy()

    @staticmethod
    def center_crop(image: np.ndarray, target_width: int, target_height: int) -> np.ndarray:
        """Crop central rectangle of specified dimensions."""
        h, w = image.shape[:2]
        tw = min(w, target_width)
        th = min(h, target_height)
        start_x = (w - tw) // 2
        start_y = (h - th) // 2
        return image[start_y : start_y + th, start_x : start_x + tw].copy()

    @classmethod
    def smart_crop_aspect_ratio(
        cls,
        image: np.ndarray,
        aspect_ratio: str = "9:16",
        focal_point: Optional[Tuple[int, int]] = None,
    ) -> np.ndarray:
        """Crop image to matching target aspect ratio (e.g. 9:16 for Reels/Shorts, 1:1, 16:9).

        If focal_point is provided as (cx, cy), centers crop on that point; otherwise centers automatically.
        """
        ratio = cls.ASPECT_RATIOS.get(aspect_ratio, 9.0 / 16.0)
        h, w = image.shape[:2]
        current_ratio = float(w) / float(h)

        if math.isclose(current_ratio, ratio, rel_tol=1e-3):
            return image.copy()

        if current_ratio > ratio:
            # Source is wider than target -> crop width
            new_w = int(round(h * ratio))
            new_h = h
        else:
            # Source is taller than target -> crop height
            new_w = w
            new_h = int(round(w / ratio))

        if focal_point is not None:
            fx, fy = focal_point
            start_x = max(0, min(w - new_w, fx - new_w // 2))
            start_y = max(0, min(h - new_h, fy - new_h // 2))
        else:
            start_x = (w - new_w) // 2
            start_y = (h - new_h) // 2

        return image[start_y : start_y + new_h, start_x : start_x + new_w].copy()

    # -----------------------------------------------------------------------
    # Color Conversions & Adjustments
    # -----------------------------------------------------------------------

    @staticmethod
    def convert_color(image: np.ndarray, conversion: str) -> np.ndarray:
        """Convert image between color spaces.

        Supported conversions:
        'bgr2rgb', 'rgb2bgr', 'bgr2gray', 'gray2bgr', 'bgr2hsv', 'hsv2bgr',
        'bgr2lab', 'lab2bgr', 'bgr2yuv', 'yuv2bgr', 'rgb2gray'
        """
        conversions = {
            "bgr2rgb": cv2.COLOR_BGR2RGB,
            "rgb2bgr": cv2.COLOR_RGB2BGR,
            "bgr2gray": cv2.COLOR_BGR2GRAY,
            "gray2bgr": cv2.COLOR_GRAY2BGR,
            "bgr2hsv": cv2.COLOR_BGR2HSV,
            "hsv2bgr": cv2.COLOR_HSV2BGR,
            "bgr2lab": cv2.COLOR_BGR2LAB,
            "lab2bgr": cv2.COLOR_LAB2BGR,
            "bgr2yuv": cv2.COLOR_BGR2YUV,
            "yuv2bgr": cv2.COLOR_YUV2BGR,
            "rgb2gray": cv2.COLOR_RGB2GRAY,
        }
        conv_key = conversion.lower().replace("-", "").replace("_", "")
        for key, code in conversions.items():
            if conv_key == key.replace("_", ""):
                return cv2.cvtColor(image, code)
        raise ValueError(f"Unsupported color conversion: {conversion}")

    @staticmethod
    def white_balance(image: np.ndarray, method: str = "gray_world") -> np.ndarray:
        """Apply automatic white balance adjustment.

        Args:
            image: BGR numpy image.
            method: 'gray_world' or 'white_patch'.
        """
        if image.ndim != 3:
            return image.copy()

        img_float = image.astype(np.float32)

        if method.lower() == "white_patch":
            # Scale each channel by its 99th percentile maximum
            b_max = np.percentile(img_float[:, :, 0], 99)
            g_max = np.percentile(img_float[:, :, 1], 99)
            r_max = np.percentile(img_float[:, :, 2], 99)
            scale = 255.0 / np.array([max(1.0, b_max), max(1.0, g_max), max(1.0, r_max)])
            balanced = img_float * scale
            return np.clip(balanced, 0, 255).astype(np.uint8)

        # Default: Gray World assumption
        b_mean = np.mean(img_float[:, :, 0])
        g_mean = np.mean(img_float[:, :, 1])
        r_mean = np.mean(img_float[:, :, 2])
        gray_mean = (b_mean + g_mean + r_mean) / 3.0

        scale_b = gray_mean / max(1e-5, b_mean)
        scale_g = gray_mean / max(1e-5, g_mean)
        scale_r = gray_mean / max(1e-5, r_mean)

        balanced = cv2.merge([
            img_float[:, :, 0] * scale_b,
            img_float[:, :, 1] * scale_g,
            img_float[:, :, 2] * scale_r,
        ])
        return np.clip(balanced, 0, 255).astype(np.uint8)

    @staticmethod
    def adjust_brightness_contrast(
        image: np.ndarray,
        alpha: float = 1.0,
        beta: float = 0.0,
    ) -> np.ndarray:
        """Linear contrast (alpha) and brightness (beta) adjustment: output = alpha * input + beta."""
        return cv2.convertScaleAbs(image, alpha=alpha, beta=beta)

    @staticmethod
    def adjust_gamma(image: np.ndarray, gamma: float = 1.0) -> np.ndarray:
        """Nonlinear gamma correction."""
        if math.isclose(gamma, 1.0, abs_tol=1e-3) or gamma <= 0:
            return image.copy()

        inv_gamma = 1.0 / gamma
        table = np.array([((i / 255.0) ** inv_gamma) * 255 for i in np.arange(0, 256)]).astype("uint8")
        return cv2.LUT(image, table)

    @staticmethod
    def adjust_saturation(image: np.ndarray, factor: float = 1.0) -> np.ndarray:
        """Adjust color saturation using HSV color space."""
        if math.isclose(factor, 1.0, abs_tol=1e-3) or image.ndim != 3:
            return image.copy()

        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * factor, 0, 255)
        hsv = hsv.astype(np.uint8)
        return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)

    @staticmethod
    def apply_clahe(
        image: np.ndarray,
        clip_limit: float = 2.0,
        tile_grid_size: Tuple[int, int] = (8, 8),
    ) -> np.ndarray:
        """Apply Contrast Limited Adaptive Histogram Equalization.

        For color images, operates on the L channel of LAB space to preserve hues.
        """
        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_grid_size)
        if image.ndim == 2:
            return clahe.apply(image)

        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        cl = clahe.apply(l)
        merged = cv2.merge((cl, a, b))
        return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)

    # -----------------------------------------------------------------------
    # Histograms & Comparisons
    # -----------------------------------------------------------------------

    @staticmethod
    def calculate_histogram(
        image: np.ndarray,
        color_space: str = "bgr",
        bins: int = 256,
    ) -> Dict[str, np.ndarray]:
        """Calculate normalized 1D histograms for image channels.

        Args:
            image: Input image.
            color_space: 'bgr', 'rgb', 'hsv', or 'gray'.
            bins: Number of histogram bins.
        """
        cs = color_space.lower()
        if cs == "gray" or image.ndim == 2:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
            hist = cv2.calcHist([gray], [0], None, [bins], [0, 256])
            cv2.normalize(hist, hist, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
            return {"gray": hist.flatten()}

        if cs == "hsv":
            hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
            h_hist = cv2.calcHist([hsv], [0], None, [180], [0, 180])
            s_hist = cv2.calcHist([hsv], [1], None, [bins], [0, 256])
            v_hist = cv2.calcHist([hsv], [2], None, [bins], [0, 256])
            for h in (h_hist, s_hist, v_hist):
                cv2.normalize(h, h, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
            return {"hue": h_hist.flatten(), "saturation": s_hist.flatten(), "value": v_hist.flatten()}

        # Default BGR
        b_hist = cv2.calcHist([image], [0], None, [bins], [0, 256])
        g_hist = cv2.calcHist([image], [1], None, [bins], [0, 256])
        r_hist = cv2.calcHist([image], [2], None, [bins], [0, 256])
        for h in (b_hist, g_hist, r_hist):
            cv2.normalize(h, h, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)

        if cs == "rgb":
            return {"r": r_hist.flatten(), "g": g_hist.flatten(), "b": b_hist.flatten()}
        return {"blue": b_hist.flatten(), "green": g_hist.flatten(), "red": r_hist.flatten()}

    @classmethod
    def equalize_histogram(
        cls,
        image: np.ndarray,
        adaptive: bool = False,
        clip_limit: float = 2.0,
    ) -> np.ndarray:
        """Equalize image histogram (global or adaptive CLAHE)."""
        if adaptive:
            return cls.apply_clahe(image, clip_limit=clip_limit)

        if image.ndim == 2:
            return cv2.equalizeHist(image)

        # In YUV space, equalize only Y channel
        yuv = cv2.cvtColor(image, cv2.COLOR_BGR2YUV)
        yuv[:, :, 0] = cv2.equalizeHist(yuv[:, :, 0])
        return cv2.cvtColor(yuv, cv2.COLOR_YUV2BGR)

    @staticmethod
    def compare_histograms(
        image1: np.ndarray,
        image2: np.ndarray,
        method: str = "correlation",
    ) -> float:
        """Compare color distribution between two images via 3D HSV histogram.

        Methods:
        - 'correlation': [ -1.0 .. 1.0 ] (1.0 = perfect match)
        - 'chi_square': [ 0.0 .. inf ) (0.0 = perfect match)
        - 'intersection': [ 0.0 .. 1.0 ] (1.0 = perfect match)
        - 'bhattacharyya': [ 0.0 .. 1.0 ] (0.0 = perfect match, 1.0 = total mismatch)
        """
        methods = {
            "correlation": cv2.HISTCMP_CORREL,
            "chi_square": cv2.HISTCMP_CHISQR,
            "chisqr": cv2.HISTCMP_CHISQR,
            "intersection": cv2.HISTCMP_INTERSECT,
            "bhattacharyya": cv2.HISTCMP_BHATTACHARYYA,
        }
        method_code = methods.get(method.lower(), cv2.HISTCMP_CORREL)

        # Compute 2D Hue-Saturation histograms
        hsv1 = cv2.cvtColor(image1, cv2.COLOR_BGR2HSV) if image1.ndim == 3 else image1
        hsv2 = cv2.cvtColor(image2, cv2.COLOR_BGR2HSV) if image2.ndim == 3 else image2

        hist1 = cv2.calcHist([hsv1], [0, 1], None, [30, 32], [0, 180, 0, 256])
        hist2 = cv2.calcHist([hsv2], [0, 1], None, [30, 32], [0, 180, 0, 256])

        cv2.normalize(hist1, hist1, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)
        cv2.normalize(hist2, hist2, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)

        score = float(cv2.compareHist(hist1, hist2, method_code))
        return round(score, 4)

    # -----------------------------------------------------------------------
    # Template Matching
    # -----------------------------------------------------------------------

    @staticmethod
    def _non_max_suppression(
        boxes: List[Tuple[int, int, int, int]],
        scores: List[float],
        overlap_thresh: float = 0.3,
    ) -> List[int]:
        """Apply non-maximum suppression to filter overlapping bounding boxes."""
        if not boxes:
            return []

        x1 = np.array([b[0] for b in boxes])
        y1 = np.array([b[1] for b in boxes])
        x2 = np.array([b[0] + b[2] for b in boxes])
        y2 = np.array([b[1] + b[3] for b in boxes])
        scores_arr = np.array(scores)

        areas = (x2 - x1 + 1) * (y2 - y1 + 1)
        order = scores_arr.argsort()[::-1]

        keep = []
        while order.size > 0:
            i = order[0]
            keep.append(int(i))

            xx1 = np.maximum(x1[i], x1[order[1:]])
            yy1 = np.maximum(y1[i], y1[order[1:]])
            xx2 = np.minimum(x2[i], x2[order[1:]])
            yy2 = np.minimum(y2[i], y2[order[1:]])

            w = np.maximum(0, xx2 - xx1 + 1)
            h = np.maximum(0, yy2 - yy1 + 1)
            intersection = w * h
            overlap = intersection / (areas[i] + areas[order[1:]] - intersection)

            inds = np.where(overlap <= overlap_thresh)[0]
            order = order[inds + 1]

        return keep

    @classmethod
    def match_template(
        cls,
        image: np.ndarray,
        template: np.ndarray,
        method: int = cv2.TM_CCOEFF_NORMED,
        threshold: float = 0.8,
        multi_scale: bool = False,
        scale_range: Tuple[float, float, int] = (0.5, 1.5, 11),
        max_matches: int = 10,
        nms_threshold: float = 0.3,
    ) -> List[TemplateMatchResult]:
        """Perform single-scale or multi-scale template matching with Non-Maximum Suppression (NMS).

        Args:
            image: Target search image (BGR or Gray).
            template: Template to locate.
            method: OpenCV template matching method code (e.g. cv2.TM_CCOEFF_NORMED).
            threshold: Confidence threshold [0..1].
            multi_scale: If True, searches across pyramid of scales.
            scale_range: (min_scale, max_scale, steps).
            max_matches: Upper limit of detected instances.
            nms_threshold: IoU overlap threshold for suppression.

        Returns:
            List of TemplateMatchResult objects.
        """
        img_gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
        tmpl_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY) if template.ndim == 3 else template

        scales = [1.0]
        if multi_scale:
            min_s, max_s, steps = scale_range
            scales = list(np.linspace(min_s, max_s, max(2, steps)))

        all_boxes: List[Tuple[int, int, int, int]] = []
        all_scores: List[float] = []
        all_scales: List[float] = []

        is_sqdiff = method in (cv2.TM_SQDIFF, cv2.TM_SQDIFF_NORMED)

        for s in scales:
            tw = int(round(tmpl_gray.shape[1] * s))
            th = int(round(tmpl_gray.shape[0] * s))
            if tw < 5 or th < 5 or tw > img_gray.shape[1] or th > img_gray.shape[0]:
                continue

            scaled_tmpl = cv2.resize(tmpl_gray, (tw, th), interpolation=cv2.INTER_AREA if s < 1.0 else cv2.INTER_CUBIC)
            res = cv2.matchTemplate(img_gray, scaled_tmpl, method)

            if is_sqdiff:
                # For SQDIFF, 0 is best match; invert score
                loc = np.where(res <= (1.0 - threshold))
                for pt in zip(*loc[::-1]):
                    score = float(1.0 - res[pt[1], pt[0]])
                    all_boxes.append((int(pt[0]), int(pt[1]), tw, th))
                    all_scores.append(score)
                    all_scales.append(float(s))
            else:
                loc = np.where(res >= threshold)
                for pt in zip(*loc[::-1]):
                    score = float(res[pt[1], pt[0]])
                    all_boxes.append((int(pt[0]), int(pt[1]), tw, th))
                    all_scores.append(score)
                    all_scales.append(float(s))

        if not all_boxes:
            return []

        keep_indices = cls._non_max_suppression(all_boxes, all_scores, overlap_thresh=nms_threshold)
        results: List[TemplateMatchResult] = []

        for idx in keep_indices[:max_matches]:
            box = all_boxes[idx]
            cx = box[0] + box[2] // 2
            cy = box[1] + box[3] // 2
            results.append(
                TemplateMatchResult(
                    box=box,
                    confidence=round(all_scores[idx], 4),
                    scale=round(all_scales[idx], 3),
                    center=(cx, cy),
                )
            )

        return results

    # -----------------------------------------------------------------------
    # Contour Detection & Shape Analysis
    # -----------------------------------------------------------------------

    @staticmethod
    def find_contours(
        image: np.ndarray,
        mode: int = cv2.RETR_EXTERNAL,
        method: int = cv2.CHAIN_APPROX_SIMPLE,
        min_area: float = 50.0,
        max_area: Optional[float] = None,
        polygon_epsilon_factor: float = 0.02,
    ) -> List[ContourInfo]:
        """Find and extract geometrical descriptors for contours in an image.

        Args:
            image: Binary or Grayscale image (or thresholded mask).
            mode: Contour retrieval mode (RETR_EXTERNAL, RETR_TREE, etc.).
            method: Contour approximation method.
            min_area: Discard contours with smaller area.
            max_area: Discard contours with larger area.
            polygon_epsilon_factor: Approximation accuracy multiplier for approxPolyDP.

        Returns:
            List of ContourInfo objects.
        """
        if image.ndim == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            # Apply Otsu threshold if not binary
            _, bin_img = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        else:
            bin_img = image

        contours, _ = cv2.findContours(bin_img, mode, method)
        results: List[ContourInfo] = []

        for c in contours:
            area = float(cv2.contourArea(c))
            if area < min_area:
                continue
            if max_area is not None and area > max_area:
                continue

            perimeter = float(cv2.arcLength(c, True))
            x, y, w, h = cv2.boundingRect(c)
            aspect_ratio = float(w) / float(h) if h > 0 else 0.0
            extent = float(area) / float(w * h) if (w * h) > 0 else 0.0

            hull = cv2.convexHull(c)
            hull_area = float(cv2.contourArea(hull))
            solidity = float(area) / hull_area if hull_area > 0 else 0.0
            is_convex = bool(cv2.isContourConvex(c))

            # Centroid via spatial moments
            moments = cv2.moments(c)
            if moments["m00"] != 0:
                cx = int(round(moments["m10"] / moments["m00"]))
                cy = int(round(moments["m01"] / moments["m00"]))
            else:
                cx, cy = x + w // 2, y + h // 2

            # Rotated min area rect
            min_rect = cv2.minAreaRect(c)
            # Min enclosing circle
            (circle_cx, circle_cy), radius = cv2.minEnclosingCircle(c)

            # Polygon approximation
            epsilon = polygon_epsilon_factor * perimeter
            approx = cv2.approxPolyDP(c, epsilon, True)

            results.append(
                ContourInfo(
                    contour=c,
                    area=round(area, 2),
                    perimeter=round(perimeter, 2),
                    bounding_box=(x, y, w, h),
                    aspect_ratio=round(aspect_ratio, 3),
                    extent=round(extent, 3),
                    solidity=round(solidity, 3),
                    centroid=(cx, cy),
                    is_convex=is_convex,
                    min_area_rect=min_rect,
                    enclosing_circle=((float(circle_cx), float(circle_cy)), float(radius)),
                    approx_polygon=approx,
                )
            )

        # Sort descending by area
        results.sort(key=lambda ci: ci.area, reverse=True)
        return results

    @staticmethod
    def filter_contours(
        contours: Sequence[ContourInfo],
        min_aspect_ratio: Optional[float] = None,
        max_aspect_ratio: Optional[float] = None,
        min_solidity: Optional[float] = None,
        max_solidity: Optional[float] = None,
        is_convex: Optional[bool] = None,
    ) -> List[ContourInfo]:
        """Filter contour list by morphological constraints."""
        filtered = []
        for c in contours:
            if min_aspect_ratio is not None and c.aspect_ratio < min_aspect_ratio:
                continue
            if max_aspect_ratio is not None and c.aspect_ratio > max_aspect_ratio:
                continue
            if min_solidity is not None and c.solidity < min_solidity:
                continue
            if max_solidity is not None and c.solidity > max_solidity:
                continue
            if is_convex is not None and c.is_convex != is_convex:
                continue
            filtered.append(c)
        return filtered

    @staticmethod
    def draw_contours(
        image: np.ndarray,
        contours: Sequence[ContourInfo],
        color: Tuple[int, int, int] = (0, 255, 0),
        thickness: int = 2,
        draw_bounding_box: bool = False,
    ) -> np.ndarray:
        """Render contours and optional bounding boxes onto a copy of the image."""
        canvas = image.copy()
        raw_contours = [c.contour for c in contours]
        cv2.drawContours(canvas, raw_contours, -1, color, thickness)

        if draw_bounding_box:
            for c in contours:
                x, y, w, h = c.bounding_box
                cv2.rectangle(canvas, (x, y), (x + w, y + h), (0, 165, 255), 1)
        return canvas

    # -----------------------------------------------------------------------
    # Video Frames & Scene Change Detection
    # -----------------------------------------------------------------------

    @staticmethod
    def get_video_metadata(video_path: Union[str, Path]) -> VideoMetadata:
        """Parse video file headers and retrieve frame rate, dimensions, duration, and codec."""
        path_str = str(video_path)
        cap = cv2.VideoCapture(path_str)
        if not cap.isOpened():
            raise ValueError(f"Could not open video file: {path_str}")

        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            fourcc_int = int(cap.get(cv2.CAP_PROP_FOURCC) or 0)

            codec = "".join([chr((fourcc_int >> 8 * i) & 0xFF) for i in range(4)])
            duration = float(frame_count / fps) if fps > 0 else 0.0

            aspect_str = f"{w}:{h}"
            if w > 0 and h > 0:
                ratio = w / h
                if math.isclose(ratio, 9.0 / 16.0, rel_tol=0.05):
                    aspect_str = "9:16"
                elif math.isclose(ratio, 16.0 / 9.0, rel_tol=0.05):
                    aspect_str = "16:9"
                elif math.isclose(ratio, 1.0, rel_tol=0.05):
                    aspect_str = "1:1"
                elif math.isclose(ratio, 4.0 / 5.0, rel_tol=0.05):
                    aspect_str = "4:5"

            return VideoMetadata(
                fps=round(fps, 2),
                frame_count=frame_count,
                width=w,
                height=h,
                duration_seconds=round(duration, 2),
                aspect_ratio=aspect_str,
                codec=codec.strip(),
            )
        finally:
            cap.release()

    @staticmethod
    def extract_frame_at_time(
        video_path: Union[str, Path],
        timestamp_sec: float,
    ) -> Optional[np.ndarray]:
        """Extract a single frame at target timestamp in seconds."""
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None
        try:
            cap.set(cv2.CAP_PROP_POS_MSEC, timestamp_sec * 1000.0)
            success, frame = cap.read()
            return frame if success else None
        finally:
            cap.release()

    @staticmethod
    def extract_frame_at_index(
        video_path: Union[str, Path],
        frame_idx: int,
    ) -> Optional[np.ndarray]:
        """Extract a single frame by zero-based frame index."""
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None
        try:
            cap.set(cv2.CAP_PROP_POS_FRAMES, float(frame_idx))
            success, frame = cap.read()
            return frame if success else None
        finally:
            cap.release()

    @staticmethod
    def iter_frames(
        video_path: Union[str, Path],
        sample_fps: Optional[float] = None,
        max_frames: Optional[int] = None,
    ) -> Generator[Tuple[int, float, np.ndarray], None, None]:
        """Iterate through video frames, optionally downsampling to sample_fps.

        Yields:
            (frame_index, timestamp_sec, frame_bgr)
        """
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError(f"Could not open video file: {video_path}")

        try:
            video_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            step = 1
            if sample_fps is not None and sample_fps > 0 and sample_fps < video_fps:
                step = max(1, int(round(video_fps / sample_fps)))

            idx = 0
            yielded = 0
            while True:
                success, frame = cap.read()
                if not success:
                    break

                if idx % step == 0:
                    timestamp = float(idx / video_fps)
                    yield (idx, round(timestamp, 3), frame)
                    yielded += 1
                    if max_frames is not None and yielded >= max_frames:
                        break
                idx += 1
        finally:
            cap.release()

    @classmethod
    def detect_keyframes(
        cls,
        video_path: Union[str, Path],
        threshold: float = 0.35,
        max_keyframes: int = 50,
        sample_fps: float = 2.0,
    ) -> List[KeyframeInfo]:
        """Detect key visual scene changes across a video stream.

        Uses Bhattacharyya distance between successive color histograms.
        """
        keyframes: List[KeyframeInfo] = []
        prev_hist: Optional[np.ndarray] = None

        for idx, ts, frame in cls.iter_frames(video_path, sample_fps=sample_fps):
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
            cv2.normalize(hist, hist, alpha=0, beta=1, norm_type=cv2.NORM_MINMAX)

            if prev_hist is None:
                # Always register first frame
                keyframes.append(
                    KeyframeInfo(
                        frame_index=idx,
                        timestamp_sec=ts,
                        difference_score=1.0,
                        frame=frame.copy(),
                    )
                )
                prev_hist = hist
                continue

            diff = float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA))
            if diff >= threshold:
                keyframes.append(
                    KeyframeInfo(
                        frame_index=idx,
                        timestamp_sec=ts,
                        difference_score=round(diff, 4),
                        frame=frame.copy(),
                    )
                )
                prev_hist = hist
                if len(keyframes) >= max_keyframes:
                    break
            else:
                # Gradual temporal smoothing
                prev_hist = 0.7 * prev_hist + 0.3 * hist

        return keyframes

    @staticmethod
    def save_video_frames(
        frames: Sequence[np.ndarray],
        output_path: Union[str, Path],
        fps: float = 30.0,
        codec: str = "mp4v",
    ) -> bool:
        """Write a sequence of BGR frames into a video file."""
        if not frames:
            return False

        h, w = frames[0].shape[:2]
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        fourcc = cv2.VideoWriter_fourcc(*codec)
        writer = cv2.VideoWriter(str(path), fourcc, fps, (w, h), True)
        if not writer.isOpened():
            raise IOError(f"Could not open VideoWriter for {output_path}")

        try:
            for f in frames:
                if f.shape[:2] != (h, w):
                    f = cv2.resize(f, (w, h))
                writer.write(f)
            return True
        finally:
            writer.release()

    # -----------------------------------------------------------------------
    # Motion Detection
    # -----------------------------------------------------------------------

    @staticmethod
    def detect_motion_frame_diff(
        prev_frame: np.ndarray,
        curr_frame: np.ndarray,
        threshold: int = 25,
        min_contour_area: float = 400.0,
    ) -> MotionDetectionResult:
        """Detect motion between consecutive frames using absolute frame differencing.

        Args:
            prev_frame: Prior frame.
            curr_frame: Current frame.
            threshold: Pixel intensity difference threshold [0..255].
            min_contour_area: Ignore moving blobs smaller than this area.

        Returns:
            MotionDetectionResult.
        """
        # Ensure grayscale
        g_prev = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY) if prev_frame.ndim == 3 else prev_frame
        g_curr = cv2.cvtColor(curr_frame, cv2.COLOR_BGR2GRAY) if curr_frame.ndim == 3 else curr_frame

        if g_prev.shape != g_curr.shape:
            g_curr = cv2.resize(g_curr, (g_prev.shape[1], g_prev.shape[0]))

        # Smooth to suppress sensor noise
        b_prev = cv2.GaussianBlur(g_prev, (7, 7), 0)
        b_curr = cv2.GaussianBlur(g_curr, (7, 7), 0)

        diff = cv2.absdiff(b_prev, b_curr)
        _, thresh = cv2.threshold(diff, threshold, 255, cv2.THRESH_BINARY)
        # Dilate to fill holes in motion blobs
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        dilated = cv2.dilate(thresh, kernel, iterations=2)

        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes: List[Tuple[int, int, int, int]] = []
        moving_pixels = 0

        for c in contours:
            area = cv2.contourArea(c)
            if area >= min_contour_area:
                x, y, w, h = cv2.boundingRect(c)
                boxes.append((x, y, w, h))
                moving_pixels += int(area)

        total_pixels = g_prev.size
        motion_ratio = float(moving_pixels / total_pixels) if total_pixels > 0 else 0.0
        motion_score = min(1.0, motion_ratio * 10.0)  # Scale to reasonable indicator

        return MotionDetectionResult(
            motion_score=round(motion_score, 4),
            motion_detected=len(boxes) > 0,
            bounding_boxes=boxes,
            motion_mask=dilated,
            moving_area_ratio=round(motion_ratio, 4),
        )

    @staticmethod
    def calculate_optical_flow(
        prev_frame: np.ndarray,
        curr_frame: np.ndarray,
        grid_step: int = 16,
    ) -> Tuple[np.ndarray, Tuple[float, float]]:
        """Compute Farneback dense optical flow between consecutive frames.

        Returns:
            Tuple of (flow_field_array, (mean_dx, mean_dy)).
        """
        g_prev = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY) if prev_frame.ndim == 3 else prev_frame
        g_curr = cv2.cvtColor(curr_frame, cv2.COLOR_BGR2GRAY) if curr_frame.ndim == 3 else curr_frame

        if g_prev.shape != g_curr.shape:
            g_curr = cv2.resize(g_curr, (g_prev.shape[1], g_prev.shape[0]))

        flow = cv2.calcOpticalFlowFarneback(
            g_prev,
            g_curr,
            None,
            pyr_scale=0.5,
            levels=3,
            winsize=15,
            iterations=3,
            poly_n=5,
            poly_sigma=1.2,
            flags=0,
        )

        # Average direction vector across active movement
        dx = flow[:, :, 0]
        dy = flow[:, :, 1]
        magnitude = np.sqrt(dx ** 2 + dy ** 2)
        mask = magnitude > 0.5

        if np.any(mask):
            mean_dx = float(np.mean(dx[mask]))
            mean_dy = float(np.mean(dy[mask]))
        else:
            mean_dx, mean_dy = 0.0, 0.0

        return flow, (round(mean_dx, 3), round(mean_dy, 3))


# ---------------------------------------------------------------------------
# Background Subtractor Helper Class
# ---------------------------------------------------------------------------

class BackgroundSubtractorMotionDetector:
    """Stateful motion detector leveraging MOG2 or KNN background subtraction."""

    def __init__(
        self,
        method: str = "mog2",
        history: int = 500,
        var_threshold: float = 16.0,
        detect_shadows: bool = True,
        min_contour_area: float = 500.0,
    ) -> None:
        self.method = method.lower()
        self.min_contour_area = min_contour_area

        if self.method == "knn":
            self.subtractor = cv2.createBackgroundSubtractorKNN(
                history=history,
                dist2Threshold=var_threshold * 25.0,
                detectShadows=detect_shadows,
            )
        else:
            self.subtractor = cv2.createBackgroundSubtractorMOG2(
                history=history,
                varThreshold=var_threshold,
                detectShadows=detect_shadows,
            )

    def apply(self, frame: np.ndarray, learning_rate: float = -1.0) -> MotionDetectionResult:
        """Process frame and return motion bounding boxes and foreground mask."""
        fg_mask = self.subtractor.apply(frame, learningRate=learning_rate)
        # Suppress shadows (shadow value is 127 in OpenCV MOG2/KNN)
        _, clean_mask = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        clean_mask = cv2.morphologyEx(clean_mask, cv2.MORPH_OPEN, kernel)
        clean_mask = cv2.dilate(clean_mask, kernel, iterations=2)

        contours, _ = cv2.findContours(clean_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes: List[Tuple[int, int, int, int]] = []
        moving_area = 0

        for c in contours:
            area = cv2.contourArea(c)
            if area >= self.min_contour_area:
                x, y, w, h = cv2.boundingRect(c)
                boxes.append((x, y, w, h))
                moving_area += int(area)

        total_area = frame.shape[0] * frame.shape[1]
        ratio = float(moving_area / total_area) if total_area > 0 else 0.0

        return MotionDetectionResult(
            motion_score=round(min(1.0, ratio * 10.0), 4),
            motion_detected=len(boxes) > 0,
            bounding_boxes=boxes,
            motion_mask=clean_mask,
            moving_area_ratio=round(ratio, 4),
        )


# Global singleton instance for convenience
opencv_processor = OpenCVProcessor()
