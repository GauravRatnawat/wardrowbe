"""Face based color analysis.

Photo gives skin undertone and depth. Hair color gives contrast. The rest is
heuristics, so every result stays user correctable.
"""

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from app.services.image_service import open_bounded_upload
from app.utils import color_profile as palette_rules


class FaceNotFoundError(Exception):
    pass


class ColorAnalysisUnavailableError(Exception):
    pass


class InvalidHairColorError(Exception):
    pass


@dataclass(frozen=True)
class SkinReading:
    lightness: float
    a: float
    b: float
    ita: float
    hue: float
    face_ratio: float
    pixel_count: int


def _load_cv2():
    try:
        import cv2
        import numpy as np
    except ImportError as exc:  # pragma: no cover - dependency is in requirements
        raise ColorAnalysisUnavailableError(
            "Color analysis needs OpenCV. Install opencv-python-headless."
        ) from exc
    return cv2, np


def _face_box(cv2, np, rgb) -> tuple[int, int, int, int]:
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    cascade = cv2.CascadeClassifier(cascade_path)
    faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
    if len(faces) == 0:
        raise FaceNotFoundError
    x, y, width, height = max(faces, key=lambda box: box[2] * box[3])
    return int(x), int(y), int(width), int(height)


def _skin_pixels(cv2, np, rgb, box) -> tuple[Any, Any]:
    """Return LAB values and the skin mask for both cheek patches."""
    x, y, width, height = box
    crop = rgb[y : y + height, x : x + width]
    crop_h, crop_w = crop.shape[:2]
    top, bottom = int(crop_h * 0.55), int(crop_h * 0.80)
    left = crop[int(top) : int(bottom), int(crop_w * 0.08) : int(crop_w * 0.34)]
    right = crop[int(top) : int(bottom), int(crop_w * 0.66) : int(crop_w * 0.92)]
    if left.size == 0 or right.size == 0:
        raise FaceNotFoundError

    patches = np.concatenate([left, right], axis=1)
    ycc = cv2.cvtColor(patches, cv2.COLOR_RGB2YCrCb)
    mask = (
        (ycc[..., 0] > 40)
        & (ycc[..., 1] > 133)
        & (ycc[..., 1] < 173)
        & (ycc[..., 2] > 77)
        & (ycc[..., 2] < 127)
    )
    if int(mask.sum()) == 0:
        # Tight YCrCb range can miss deep or very pale skin. Fall back to the whole patch.
        mask = np.ones(patches.shape[:2], dtype=bool)

    lab = cv2.cvtColor(patches.astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)
    return lab[mask], mask


def analyze_image(image: Image.Image, hair_color: str | None) -> dict:
    """Read a face and return a stored color profile."""
    if hair_color is not None and not palette_rules.is_valid_hair_color(hair_color):
        raise InvalidHairColorError(hair_color)

    cv2, np = _load_cv2()

    # Phone photos are far larger than the detector needs and the downsample kills noise.
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((1024, 1024))

    rgb = np.asarray(image)
    box = _face_box(cv2, np, rgb)
    values, _ = _skin_pixels(cv2, np, rgb, box)

    lightness, a, b = (float(v) for v in np.median(values, axis=0))
    # b* near zero makes the angle explode. Skin b* is normally well positive.
    safe_b = max(b, 0.5)
    ita = math.degrees(math.atan((lightness - 50.0) / safe_b))
    hue = math.degrees(math.atan2(b, a)) if (a or b) else 0.0

    reading = SkinReading(
        lightness=lightness,
        a=a,
        b=b,
        ita=ita,
        hue=hue,
        face_ratio=box[2] / max(image.width, 1),
        pixel_count=int(len(values)),
    )
    return build_profile_from_reading(reading, hair_color)


def build_profile_from_reading(reading: SkinReading, hair_color: str | None) -> dict:
    depth = palette_rules.classify_depth(reading.ita)
    undertone = palette_rules.classify_undertone(reading.hue)
    contrast = palette_rules.classify_contrast(reading.lightness / 100.0, hair_color)
    season = palette_rules.resolve_season(undertone, depth, contrast)
    confidence = palette_rules.reading_confidence(
        reading.face_ratio,
        reading.pixel_count,
        reading.lightness,
        math.hypot(reading.a, reading.b),
    )
    if hair_color is None:
        # Contrast defaulted to brown hair, so the season is a guess.
        confidence = round(confidence * 0.75, 2)

    return {
        "undertone": undertone,
        "depth": depth,
        "contrast": contrast,
        "season": season,
        "source": "selfie",
        "confidence": confidence,
        "hair_color": hair_color,
        "enabled": True,
        "analyzed_at": datetime.now(UTC).isoformat(),
    }


def analyze_upload(content: bytes, filename: str | None, hair_color: str | None) -> dict:
    """Open an upload with the same decoder bounds as the wardrobe pipeline."""
    ext = Path(filename or "").suffix.lower()
    image = open_bounded_upload(content, ext)
    return analyze_image(image, hair_color)


def manual_profile(
    current: dict | None,
    *,
    season: str | None = None,
    undertone: str | None = None,
    depth: str | None = None,
    contrast: str | None = None,
    hair_color: str | None = None,
    enabled: bool | None = None,
) -> dict:
    """Build a manual profile. A picked season fills the axes it was missing."""
    base = dict(current or {})

    if season is not None:
        meta = palette_rules.season_meta(season)
        base["season"] = season
        base["undertone"] = meta["undertone"]
        base["depth"] = meta["depth"]
        base["contrast"] = meta["contrast"]
    else:
        base.setdefault("undertone", "neutral")
        base.setdefault("depth", "medium")
        base.setdefault("contrast", "medium")
        if undertone is not None:
            base["undertone"] = undertone
        if depth is not None:
            base["depth"] = depth
        if contrast is not None:
            base["contrast"] = contrast
        base["season"] = palette_rules.resolve_season(
            base["undertone"], base["depth"], base["contrast"]
        )

    if hair_color is not None:
        base["hair_color"] = hair_color
    if enabled is not None:
        base["enabled"] = enabled
    base.setdefault("hair_color", None)
    base.setdefault("enabled", True)
    base.setdefault("confidence", 1.0)
    base.setdefault("source", "manual")
    base.setdefault("analyzed_at", None)
    if season is not None or any(value is not None for value in (undertone, depth, contrast)):
        # The axes no longer come from the photo, so the reading confidence is stale.
        base["source"] = "manual"
        base["confidence"] = 1.0
    return base
