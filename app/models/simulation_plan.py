from pydantic import BaseModel, Field, model_validator

from app.models.room_input import Position3D


class SurfaceOverlay(BaseModel):
    """A partial covering (window, sofa, ...) blended over a surface."""

    material_name: str
    coverage_ratio: float = Field(ge=0.0, le=1.0)
    description: str = ""


class SurfacePlan(BaseModel):
    base_material_name: str
    overlays: list[SurfaceOverlay] = []


class RoomDimensions(BaseModel):
    length_m: float = Field(gt=0)
    width_m: float = Field(gt=0)
    height_m: float = Field(gt=0)


class SurfaceMaterialsPlan(BaseModel):
    west: SurfacePlan
    east: SurfacePlan
    south: SurfacePlan
    north: SurfacePlan
    floor: SurfacePlan
    ceiling: SurfacePlan


class AcousticSimulationPlan(BaseModel):
    """
    Full pyroomacoustics simulation input, produced by the LLM
    from the validated RoomFormInput.
    """

    room_dimensions: RoomDimensions
    surfaces: SurfaceMaterialsPlan
    listener_position: Position3D
    speaker_position: Position3D
    assumptions: list[str] = []

    @model_validator(mode="after")
    def _validate_positions_inside_room(self) -> "AcousticSimulationPlan":
        dimensions = self.room_dimensions

        positions = {
            "listener_position": self.listener_position,
            "speaker_position": self.speaker_position,
        }

        for name, position in positions.items():
            inside = (
                0 < position.x_m < dimensions.length_m
                and 0 < position.y_m < dimensions.width_m
                and 0 < position.z_m < dimensions.height_m
            )

            if not inside:
                raise ValueError(
                    f"{name} is outside the room: "
                    f"{position.model_dump()} vs "
                    f"{dimensions.model_dump()}"
                )

        return self
