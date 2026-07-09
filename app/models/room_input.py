from pydantic import BaseModel, Field

from app.models.entities import MaterialType
from app.models.entities import SpeakerPositionRelativeToListener


class Position3D(BaseModel):
    x_m: float = Field(ge=0)
    y_m: float = Field(ge=0)
    z_m: float = Field(ge=0)


class RoomFormInput(BaseModel):
    length_m: float = Field(gt=0)
    width_m: float = Field(gt=0)
    height_m: float = Field(gt=0)

    wall_material: MaterialType
    floor_material: MaterialType
    ceiling_material: MaterialType

    glass_window_area_m2: float = Field(ge=0)

    sofa_seats: int = Field(
        ge=0,
        le=12,
    )

    listening_distance_m: float = Field(gt=0)

    speaker_position_relative_to_listener: (
        SpeakerPositionRelativeToListener
    )
