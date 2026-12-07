import math
import re

import pytest

from app.services.color_analysis_service import (
    SkinReading,
    build_profile_from_reading,
    manual_profile,
)
from app.utils import color_profile as cp

HEX = re.compile(r"^#[0-9A-F]{6}$")


def test_palette_covers_every_season():
    assert len(cp.SEASON_IDS) == 12
    for season in cp.SEASON_IDS:
        meta = cp.season_meta(season)
        assert meta["label"]
        assert meta["description"]
        assert len(meta["palette"]) >= 8
        assert len(meta["avoid"]) >= 4
        assert meta["families"]
        assert meta["avoid_families"]
        assert meta["undertone"] in cp.UNDERTONES
        assert meta["depth"] in ("light", "medium", "deep")
        assert meta["contrast"] in cp.CONTRASTS
        for color in meta["palette"] + meta["avoid"]:
            assert HEX.match(color["hex"]), f"{season} has bad hex {color}"
            assert color["name"]


@pytest.mark.parametrize(
    ("ita", "expected"),
    [
        (60.0, "fair"),
        (55.5, "fair"),
        (50.0, "light"),
        (41.5, "light"),
        (35.0, "medium"),
        (28.5, "medium"),
        (15.0, "tan"),
        (10.5, "tan"),
        (0.0, "deep"),
    ],
)
def test_depth_bands(ita, expected):
    assert cp.classify_depth(ita) == expected


@pytest.mark.parametrize(
    ("hue", "expected"),
    [(70.0, "warm"), (55.0, "warm"), (50.0, "neutral"), (48.0, "cool"), (30.0, "cool")],
)
def test_undertone_bands(hue, expected):
    assert cp.classify_undertone(hue) == expected


def test_undertone_handles_nan():
    assert cp.classify_undertone(math.nan) == "neutral"


@pytest.mark.parametrize(
    ("skin", "hair", "expected"),
    [
        (0.72, "black", "high"),
        (0.72, "light_brown", "medium"),
        (0.72, "blonde", "low"),
        (0.30, "brown", "low"),
    ],
)
def test_contrast_bands(skin, hair, expected):
    assert cp.classify_contrast(skin, hair) == expected


def test_contrast_defaults_to_brown_hair():
    assert cp.classify_contrast(0.72, None) == cp.classify_contrast(0.72, "brown")
    assert cp.classify_contrast(0.72, "neon") == cp.classify_contrast(0.72, "brown")


@pytest.mark.parametrize(
    ("undertone", "depth", "contrast", "expected"),
    [
        ("warm", "medium", "low", "soft_autumn"),
        ("warm", "light", "high", "clear_spring"),
        ("warm", "deep", "medium", "deep_autumn"),
        ("cool", "light", "low", "light_summer"),
        ("cool", "medium", "high", "clear_winter"),
        ("cool", "deep", "high", "deep_winter"),
        ("neutral", "medium", "medium", "soft_autumn"),
        ("neutral", "deep", "high", "deep_winter"),
        ("neutral", "light", "low", "light_summer"),
    ],
)
def test_season_resolution(undertone, depth, contrast, expected):
    assert cp.resolve_season(undertone, depth, contrast) == expected


def test_depth_folds_to_three_bands():
    assert cp.collapse_depth("fair") == "light"
    assert cp.collapse_depth("tan") == "medium"
    assert cp.collapse_depth("deep") == "deep"


def test_prompt_lines_skips_disabled_or_missing():
    assert cp.prompt_lines(None) == []
    assert cp.prompt_lines({"season": "deep_autumn", "enabled": False}) == []
    assert cp.prompt_lines({"season": "unknown", "enabled": True}) == []


def test_prompt_lines_mentions_palette_and_avoid():
    profile = {
        "season": "deep_autumn",
        "undertone": "warm",
        "depth": "deep",
        "contrast": "medium",
        "enabled": True,
    }
    lines = cp.prompt_lines(profile)
    assert len(lines) == 3
    assert "Deep Autumn" in lines[0]
    assert "warm undertone" in lines[0]
    assert "chocolate" in lines[1]
    assert "icy pink" in lines[2]


def test_public_profile_derives_palette():
    assert cp.public_profile(None) is None
    assert cp.public_profile({"season": "nope"}) is None

    profile = cp.public_profile({"season": "deep_autumn", "enabled": True})
    assert profile is not None
    assert profile["label"] == "Deep Autumn"
    assert len(profile["palette"]) == 8
    assert profile["families"]


def test_build_profile_from_reading():
    reading = SkinReading(
        lightness=68.0,
        a=12.0,
        b=18.0,
        ita=45.0,
        hue=56.3,
        face_ratio=0.4,
        pixel_count=5000,
    )
    profile = build_profile_from_reading(reading, "black")
    assert profile["undertone"] == "warm"
    assert profile["depth"] == "light"
    assert profile["contrast"] == "high"
    assert profile["season"] == "clear_spring"
    assert profile["source"] == "selfie"
    assert 0.05 <= profile["confidence"] <= 0.9
    assert profile["enabled"] is True
    assert profile["analyzed_at"]


def test_missing_hair_lowers_confidence():
    reading = SkinReading(68.0, 12.0, 18.0, 45.0, 56.3, 0.4, 5000)
    with_hair = build_profile_from_reading(reading, "black")
    without_hair = build_profile_from_reading(reading, None)
    assert without_hair["confidence"] < with_hair["confidence"]


def test_manual_profile_season_wins():
    profile = manual_profile(
        None,
        season="deep_autumn",
        undertone="cool",
        hair_color="black",
    )
    assert profile["season"] == "deep_autumn"
    assert profile["undertone"] == "warm"
    assert profile["depth"] == "deep"
    assert profile["source"] == "manual"
    assert profile["enabled"] is True


def test_manual_profile_axes_resolve_season():
    profile = manual_profile(None, undertone="cool", depth="deep", contrast="high")
    assert profile["season"] == "deep_winter"


def test_manual_toggle_keeps_selfie_details():
    current = {
        "season": "deep_autumn",
        "undertone": "warm",
        "depth": "deep",
        "contrast": "medium",
        "source": "selfie",
        "confidence": 0.71,
        "hair_color": "black",
        "enabled": True,
        "analyzed_at": "2026-12-01T10:00:00+00:00",
    }
    profile = manual_profile(current, enabled=False)
    assert profile["enabled"] is False
    assert profile["source"] == "selfie"
    assert profile["confidence"] == 0.71
    assert profile["season"] == "deep_autumn"


def test_manual_axis_change_drops_the_photo_confidence():
    current = {
        "season": "deep_autumn",
        "undertone": "warm",
        "depth": "deep",
        "contrast": "medium",
        "source": "selfie",
        "confidence": 0.71,
        "hair_color": "black",
        "enabled": True,
        "analyzed_at": "2026-12-01T10:00:00+00:00",
    }
    profile = manual_profile(current, depth="light")
    assert profile["source"] == "manual"
    assert profile["confidence"] == 1.0
    assert profile["depth"] == "light"
    assert profile["analyzed_at"] == "2026-12-01T10:00:00+00:00"


_PROFILE = {
    "season": "deep_autumn",
    "undertone": "warm",
    "depth": "deep",
    "contrast": "medium",
    "enabled": True,
}


def _weather():
    from datetime import datetime

    from app.services.weather_service import WeatherData

    return WeatherData(
        temperature=18.0,
        feels_like=17.0,
        humidity=50,
        precipitation_chance=0,
        precipitation_mm=0.0,
        wind_speed=5.0,
        condition="sunny",
        condition_code=0,
        is_day=True,
        uv_index=3.0,
        timestamp=datetime.now(),
    )


def test_suggestion_cache_context_tracks_color_profile():
    from app.models.outfit import TimeOfDay
    from app.services.recommendation_service import suggestion_context

    weather = _weather()
    cold = suggestion_context(weather, TimeOfDay.morning, None, None, _PROFILE)
    warm = suggestion_context(
        weather, TimeOfDay.morning, None, None, {**_PROFILE, "season": "cool_winter"}
    )
    assert cold["color_profile"] != warm["color_profile"]


def test_preferences_prompt_carries_the_palette():
    from app.services.recommendation_service import RecommendationService

    service = RecommendationService.__new__(RecommendationService)
    text = service._format_preferences_for_prompt(None, color_profile=_PROFILE)
    assert "Deep Autumn" in text
    assert "chocolate" in text
    assert "icy pink" in text


def test_preferences_prompt_skips_disabled_profile():
    from app.services.recommendation_service import RecommendationService

    service = RecommendationService.__new__(RecommendationService)
    text = service._format_preferences_for_prompt(
        None, color_profile={**_PROFILE, "enabled": False}
    )
    assert "Deep Autumn" not in text


def test_analyze_image_without_a_face_is_refused():
    from PIL import Image

    from app.services.color_analysis_service import FaceNotFoundError, analyze_image

    with pytest.raises(FaceNotFoundError):
        analyze_image(Image.new("RGB", (256, 256), (120, 90, 70)), None)
