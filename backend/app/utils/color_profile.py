"""Personal color analysis rules.

Pure functions only. The face detection lives in color_analysis_service.py so this
module stays importable and testable without OpenCV.
"""

import json
import math
from pathlib import Path
from typing import Any

_SEASONS_PATH = Path(__file__).parent.parent / "data" / "color_seasons.json"
SEASONS: dict[str, dict[str, Any]] = json.loads(_SEASONS_PATH.read_text())
SEASON_IDS: tuple[str, ...] = tuple(SEASONS)

UNDERTONES = ("warm", "cool", "neutral")
DEPTHS = ("fair", "light", "medium", "tan", "deep")
CONTRASTS = ("low", "medium", "high")

# Hair is only used for contrast, so the values are plain relative luminance.
HAIR_LUMINANCE: dict[str, float] = {
    "black": 0.05,
    "dark_brown": 0.12,
    "brown": 0.22,
    "light_brown": 0.35,
    "blonde": 0.60,
    "red": 0.28,
    "gray": 0.52,
    "white": 0.85,
}
DEFAULT_HAIR = "brown"

# Skin hue angle from CIELAB. Warm skin leans yellow (higher b), cool leans red (higher a).
WARM_HUE_MIN = 55.0
COOL_HUE_MAX = 48.0

_DEPTH_RANK = {"light": 0, "medium": 1, "deep": 2}
_CONTRAST_RANK = {"low": 0, "medium": 1, "high": 2}

# A neutral undertone sits between warm and cool, so near-neutral soft seasons fit best.
_NEUTRAL_SEASON = {
    ("light", "low"): "light_summer",
    ("light", "medium"): "light_spring",
    ("light", "high"): "clear_spring",
    ("medium", "low"): "soft_summer",
    ("medium", "medium"): "soft_autumn",
    ("medium", "high"): "clear_winter",
    ("deep", "low"): "soft_autumn",
    ("deep", "medium"): "deep_autumn",
    ("deep", "high"): "deep_winter",
}


def is_valid_season(season: str | None) -> bool:
    return season in SEASONS


def is_valid_hair_color(hair: str | None) -> bool:
    return hair in HAIR_LUMINANCE


def collapse_depth(depth: str) -> str:
    """Five measured depths fold into three season depths."""
    if depth in ("fair", "light"):
        return "light"
    if depth in ("medium", "tan"):
        return "medium"
    return "deep"


def classify_depth(ita: float) -> str:
    """Individual Typology Angle to a depth band."""
    if ita > 55:
        return "fair"
    if ita > 41:
        return "light"
    if ita > 28:
        return "medium"
    if ita > 10:
        return "tan"
    return "deep"


def classify_undertone(hue: float) -> str:
    if not math.isfinite(hue):
        return "neutral"
    if hue >= WARM_HUE_MIN:
        return "warm"
    if hue <= COOL_HUE_MAX:
        return "cool"
    return "neutral"


def classify_contrast(skin_lightness: float, hair_color: str | None) -> str:
    """Contrast between skin and hair. skin_lightness is L* scaled to 0..1."""
    hair = hair_color if hair_color in HAIR_LUMINANCE else DEFAULT_HAIR
    delta = abs(skin_lightness - HAIR_LUMINANCE[hair])
    if delta >= 0.40:
        return "high"
    if delta >= 0.20:
        return "medium"
    return "low"


def resolve_season(undertone: str, depth: str, contrast: str) -> str:
    """Pick the closest of the twelve seasons."""
    band = collapse_depth(depth)
    if undertone == "neutral":
        return _NEUTRAL_SEASON[(band, contrast)]

    best_season = SEASON_IDS[0]
    best_score = math.inf
    for season in SEASON_IDS:
        meta = SEASONS[season]
        score = 0.0
        if meta["undertone"] != undertone:
            score += 3.0
        score += abs(_DEPTH_RANK[meta["depth"]] - _DEPTH_RANK[band])
        score += 0.5 * abs(_CONTRAST_RANK[meta["contrast"]] - _CONTRAST_RANK[contrast])
        if score < best_score:
            best_score = score
            best_season = season
    return best_season


def reading_confidence(
    face_ratio: float, pixel_count: int, lightness: float, chroma: float
) -> float:
    """How much to trust the photo reading. Shaky light or makeup lowers it."""
    score = 0.9
    if face_ratio < 0.12:
        score -= 0.30
    if pixel_count < 400:
        score -= 0.25
    if lightness < 25 or lightness > 88:
        score -= 0.25
    if chroma > 35:
        score -= 0.20
    elif chroma < 8:
        score -= 0.15
    return round(min(0.9, max(0.05, score)), 2)


def season_meta(season: str) -> dict[str, Any]:
    return SEASONS[season]


def public_profile(profile: dict[str, Any] | None) -> dict[str, Any] | None:
    """Stored profile plus the palette derived from its season."""
    if not profile:
        return None
    meta = SEASONS.get(profile.get("season", ""))
    if meta is None:
        return None
    return {
        **profile,
        "label": meta["label"],
        "description": meta["description"],
        "palette": meta["palette"],
        "avoid": meta["avoid"],
        "families": meta["families"],
        "avoid_families": meta["avoid_families"],
    }


def prompt_lines(profile: dict[str, Any] | None) -> list[str]:
    """Three short prompt lines. Empty when the user turned the feature off."""
    if not profile or not profile.get("enabled"):
        return []
    meta = SEASONS.get(profile.get("season", ""))
    if meta is None:
        return []

    palette_names = ", ".join(color["name"].lower() for color in meta["palette"][:6])
    avoid_names = ", ".join(color["name"].lower() for color in meta["avoid"][:4])
    families = ", ".join(meta["families"][:6])
    return [
        (
            f"- Complexion: {profile.get('undertone', 'neutral')} undertone, "
            f"{profile.get('depth', 'medium')} depth, {profile.get('contrast', 'medium')} "
            f"contrast (personal palette: {meta['label']})"
        ),
        f"- Colors that flatter this complexion: {families}. Examples: {palette_names}",
        f"- Colors that wash this complexion out: {avoid_names}",
    ]
