"""Personal color profile schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from app.utils.color_profile import (
    CONTRASTS,
    DEPTHS,
    HAIR_LUMINANCE,
    SEASON_IDS,
    UNDERTONES,
    is_valid_hair_color,
    is_valid_season,
)

Undertone = Literal["warm", "cool", "neutral"]
Depth = Literal["fair", "light", "medium", "tan", "deep"]
Contrast = Literal["low", "medium", "high"]
HairColor = Literal["black", "dark_brown", "brown", "light_brown", "blonde", "red", "gray", "white"]


class PaletteColor(BaseModel):
    name: str
    hex: str


class ColorProfileOut(BaseModel):
    undertone: Undertone
    depth: Depth
    contrast: Contrast
    season: str
    source: Literal["selfie", "manual"]
    confidence: float
    hair_color: str | None = None
    enabled: bool
    analyzed_at: str | None = None
    label: str
    description: str
    palette: list[PaletteColor]
    avoid: list[PaletteColor]
    families: list[str]
    avoid_families: list[str]


class ColorProfileEnvelope(BaseModel):
    profile: ColorProfileOut | None = None


class ColorProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    season: str | None = None
    undertone: Undertone | None = None
    depth: Depth | None = None
    contrast: Contrast | None = None
    hair_color: HairColor | None = None
    enabled: bool | None = None

    @field_validator("season")
    @classmethod
    def _season_is_known(cls, value: str | None) -> str | None:
        if value is not None and not is_valid_season(value):
            raise ValueError(f"season must be one of: {', '.join(SEASON_IDS)}")
        return value

    @field_validator("hair_color")
    @classmethod
    def _hair_is_known(cls, value: str | None) -> str | None:
        if value is not None and not is_valid_hair_color(value):
            raise ValueError(f"hair_color must be one of: {', '.join(HAIR_LUMINANCE)}")
        return value


__all__ = [
    "CONTRASTS",
    "DEPTHS",
    "UNDERTONES",
    "ColorProfileEnvelope",
    "ColorProfileOut",
    "ColorProfileUpdate",
    "PaletteColor",
]
