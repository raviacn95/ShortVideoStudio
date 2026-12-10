"""Scene continuity check for illustrated films: does the character in each scene still look like the anchor picture?

For every scene image it finds the main faces (YuNet, which handles cartoon faces), compares each with the anchor
character (hair/skin colour histogram of the face crop plus the clothing colour below the face), and reports:
  ERROR  character missing        no face matches the anchor
  ERROR  duplicate character      more matching faces than the cast size (the 2026-12-10 test drew two Meeras)
  WARN   weak match               a face matches only partly (outfit or hair changed)
  WARN   palette jump             the colour mix of two consecutive scenes differs strongly
It cannot read text, so garbled lettering in a picture is not caught here: the bible adds "no text" to prompts.

usage: python scripts/scene_continuity.py ANCHOR.png SCENE.png [SCENE.png ...] [--cast 1]
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

MODEL = Path(__file__).resolve().parents[1] / "studio" / "models" / "face" / "face_detection_yunet_2023mar.onnx"
MIN_FACE = 0.08          # main faces are at least this share of the image width (background crowds are smaller)
STRONG, WEAK = 0.55, 0.35
PALETTE_JUMP = 0.80


@dataclass(frozen=True)
class Finding:
    scene: str
    severity: str        # "ERROR" or "WARN"
    message: str

    def __str__(self) -> str:
        return f"{self.severity}: {self.scene}: {self.message}"


def main_faces(image: np.ndarray) -> list[tuple[int, int, int]]:
    """(x, y, width) of each main face, largest first."""
    h, w = image.shape[:2]
    detector = cv2.FaceDetectorYN.create(str(MODEL), "", (w, h), 0.5, 0.3, 5000)
    _, faces = detector.detect(image)
    boxes = [] if faces is None else [(int(f[0]), int(f[1]), int(f[2])) for f in faces if f[2] >= MIN_FACE * w]
    return sorted(boxes, key=lambda b: -b[2])


def _crop(image: np.ndarray, x0: float, y0: float, x1: float, y1: float) -> np.ndarray:
    h, w = image.shape[:2]
    return image[max(0, int(y0)):min(h, int(y1)), max(0, int(x0)):min(w, int(x1))]


def signature(image: np.ndarray, face: tuple[int, int, int]) -> tuple[np.ndarray, np.ndarray]:
    """(face-crop hue/saturation histogram, median clothing colour in Lab) of one face."""
    x, y, fw = face
    head = cv2.cvtColor(_crop(image, x, y, x + fw, y + fw * 1.1), cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([head], [0, 1], None, [16, 8], [0, 180, 0, 256])
    cv2.normalize(hist, hist)
    body = cv2.cvtColor(_crop(image, x - fw * 0.1, y + fw * 1.3, x + fw * 1.1, y + fw * 2.6), cv2.COLOR_BGR2LAB)
    return hist, np.median(body.reshape(-1, 3), axis=0)


def similarity(anchor: tuple[np.ndarray, np.ndarray], other: tuple[np.ndarray, np.ndarray]) -> float:
    """0 to 1: share of agreement between face colours and clothing colour."""
    face = max(0.0, float(cv2.compareHist(anchor[0], other[0], cv2.HISTCMP_CORREL)))
    cloth = max(0.0, 1.0 - float(np.linalg.norm(anchor[1] - other[1])) / 60.0)
    return 0.5 * face + 0.5 * cloth


def palette_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Bhattacharyya distance (0 same, 1 unlike) between two pictures' hue/saturation mix."""
    hists = []
    for im in (a, b):
        hist = cv2.calcHist([cv2.cvtColor(im, cv2.COLOR_BGR2HSV)], [0, 1], None, [18, 8], [0, 180, 0, 256])
        cv2.normalize(hist, hist, 1, 0, cv2.NORM_L1)
        hists.append(hist)
    return float(cv2.compareHist(hists[0], hists[1], cv2.HISTCMP_BHATTACHARYYA))


def check(anchor_path: Path, scene_paths: list[Path], cast: int = 1) -> tuple[list[Finding], dict[str, float]]:
    """Findings for every scene, plus each scene's best match score."""
    anchor = cv2.imread(str(anchor_path))
    faces = main_faces(anchor)
    if not faces:
        raise ValueError(f"no face found in the anchor picture {anchor_path}")
    reference = signature(anchor, faces[0])
    findings: list[Finding] = []
    scores: dict[str, float] = {}
    previous: tuple[str, np.ndarray] | None = None
    for path in scene_paths:
        image = cv2.imread(str(path))
        name = Path(path).name
        sims = sorted((similarity(reference, signature(image, f)) for f in main_faces(image)), reverse=True)
        scores[name] = round(sims[0], 2) if sims else 0.0
        likely = [s for s in sims if s >= WEAK]     # a copy in another outfit still scores above WEAK
        if not sims or sims[0] < WEAK:
            findings.append(Finding(name, "ERROR", "character missing (no face matches the anchor)"))
        elif len(likely) > cast:
            findings.append(Finding(name, "ERROR", f"duplicate character: {len(likely)} faces look like the anchor, cast is {cast}"))
        elif sims[0] < STRONG:
            findings.append(Finding(name, "WARN", f"weak match {sims[0]:.2f}: outfit or hair may have changed"))
        if previous is not None and palette_distance(previous[1], image) > PALETTE_JUMP:
            findings.append(Finding(name, "WARN", f"palette jump from {previous[0]}"))
        previous = (name, image)
    return findings, scores


def main(argv: list[str]) -> int:
    cast = int(argv[argv.index("--cast") + 1]) if "--cast" in argv else 1
    paths = [Path(a) for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] != "--cast")]
    if len(paths) < 2:
        print(__doc__)
        return 2
    findings, scores = check(paths[0], paths[1:], cast)
    for name, score in scores.items():
        print(f"{name}: match {score:.2f}")
    for finding in findings:
        print(finding)
    errors = sum(f.severity == "ERROR" for f in findings)
    print(f"{len(scores)} scenes, {errors} errors, {len(findings) - errors} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
