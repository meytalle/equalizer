from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class MaterialType(str, Enum):
    CONCRETE_BLOCK = "concrete_block"
    ROUGH_CONCRETE = "rough_concrete"
    BRICK = "brick"

    CERAMIC_TILE = "ceramic_tile"
    MARBLE = "marble"
    WOOD = "wood"
    CARPET = "carpet"

    PLASTERBOARD = "plasterboard"
    GLASS = "glass"

    UNKNOWN_HARD_SURFACE = "unknown_hard_surface"


class SpeakerPositionRelativeToListener(str, Enum):
    FRONT = "front"
    LEFT = "left"
    RIGHT = "right"
    BEHIND = "behind"


class FrequencyBand(BaseModel):
    min_hz: float = Field(ge=0)
    max_hz: float = Field(gt=0)


class FrequencyBandResult(BaseModel):
    min_hz: float
    max_hz: float
    gain_db: float
