import numpy as np
import pyroomacoustics as pra
from app.models.entities import MaterialType
from app.models.room_input import RoomFormInput
from app.models.entities import SpeakerPositionRelativeToListener

SOFA_WIDTH_PER_SEAT_M = 0.65
SOFA_HEIGHT_M = 0.9


class MaterialResolver:
    """
    Maps application MaterialType values to
    Pyroomacoustics material database profiles.
    """

    _MATERIAL_MAPPING: dict[MaterialType, str] = {
        MaterialType.CONCRETE_BLOCK: "rough_concrete",
        MaterialType.ROUGH_CONCRETE: "rough_concrete",
        MaterialType.BRICK: "brickwork",

        MaterialType.CERAMIC_TILE: "ceramic_tiles",
        MaterialType.MARBLE: "marble_floor",

        MaterialType.WOOD: "wood_1.6cm",
        MaterialType.CARPET: "carpet_thin",

        MaterialType.PLASTERBOARD: "plasterboard",

        MaterialType.GLASS: "glass_3mm",

        MaterialType.UNKNOWN_HARD_SURFACE: "hard_surface",
    }

    SOFA_MATERIAL_NAME = "chairs_medium_upholstered"
    GLASS_MATERIAL_NAME = "glass_3mm"

    def resolve(
        self,
        material_type: MaterialType,
    ) -> pra.Material:
        try:
            material_name = self._MATERIAL_MAPPING[
                material_type
            ]
        except KeyError as exc:
            raise ValueError(
                f"Unsupported material type: {material_type}"
            ) from exc

        return pra.Material(
            energy_absorption=material_name,
        )

    def resolve_sofa(self) -> pra.Material:
        return pra.Material(
            energy_absorption=self.SOFA_MATERIAL_NAME,
        )

    def resolve_glass(self) -> pra.Material:
        return pra.Material(
            energy_absorption=self.GLASS_MATERIAL_NAME,
        )


def blend_materials(
    base_material: pra.Material,
    overlay_material: pra.Material,
    coverage_ratio: float,
    description: str,
) -> pra.Material:
    """
    Builds one effective absorption profile by blending
    two materials according to surface coverage.
    """

    coverage_ratio = float(
        np.clip(
            coverage_ratio,
            0.0,
            1.0,
        )
    )

    if coverage_ratio == 0:
        return base_material

    base_profile = base_material.energy_absorption
    overlay_profile = overlay_material.energy_absorption

    base_freqs = np.asarray(
        base_profile["center_freqs"],
        dtype=float,
    )

    base_coeffs = np.asarray(
        base_profile["coeffs"],
        dtype=float,
    )

    overlay_freqs = np.asarray(
        overlay_profile["center_freqs"],
        dtype=float,
    )

    overlay_coeffs = np.asarray(
        overlay_profile["coeffs"],
        dtype=float,
    )

    interpolated_overlay_coeffs = np.interp(
        base_freqs,
        overlay_freqs,
        overlay_coeffs,
    )

    effective_coeffs = (
        base_coeffs * (1.0 - coverage_ratio)
        + interpolated_overlay_coeffs * coverage_ratio
    )

    effective_coeffs = np.clip(
        effective_coeffs,
        0.0,
        1.0,
    )

    return pra.Material(
        energy_absorption={
            "description": description,
            "center_freqs": base_freqs.tolist(),
            "coeffs": effective_coeffs.tolist(),
        }
    )


def apply_glass_window(
    wall_materials: dict[str, pra.Material],
    glass_material: pra.Material,
    glass_window_area_m2: float,
    room_input: RoomFormInput,
) -> dict[str, pra.Material]:
    """
    Product assumption:
    there is one glass window on the wall to
    the speaker's right.
    """

    if glass_window_area_m2 == 0:
        return wall_materials

    window_wall = _get_speaker_right_wall(
        room_input.speaker_position_relative_to_listener
    )

    wall_area_m2 = _get_wall_area(
        wall_name=window_wall,
        room_input=room_input,
    )

    if glass_window_area_m2 > wall_area_m2:
        raise ValueError(
            "Glass window area cannot be larger than "
            f"the {window_wall} wall area"
        )

    coverage_ratio = (
        glass_window_area_m2 / wall_area_m2
    )

    wall_materials[window_wall] = blend_materials(
        base_material=wall_materials[window_wall],
        overlay_material=glass_material,
        coverage_ratio=coverage_ratio,
        description=(
            f"{window_wall} wall with glass window"
        ),
    )

    return wall_materials


def apply_sofa_to_north_wall(
    wall_material: pra.Material,
    sofa_material: pra.Material,
    sofa_seats: int,
    room_length_m: float,
    room_height_m: float,
) -> pra.Material:
    """
    Product assumption:
    the sofa is positioned against the north wall.
    """

    if sofa_seats == 0:
        return wall_material

    north_wall_area_m2 = (
        room_length_m * room_height_m
    )

    sofa_width_m = min(
        sofa_seats * SOFA_WIDTH_PER_SEAT_M,
        room_length_m,
    )

    sofa_area_m2 = (
        sofa_width_m * SOFA_HEIGHT_M
    )

    coverage_ratio = (
        sofa_area_m2 / north_wall_area_m2
    )

    return blend_materials(
        base_material=wall_material,
        overlay_material=sofa_material,
        coverage_ratio=coverage_ratio,
        description=(
            "North wall with sofa approximation"
        ),
    )


def _get_speaker_right_wall(
    speaker_position: SpeakerPositionRelativeToListener,
) -> str:
    """
    Room orientation convention:

    FRONT:
        Speaker is south of listener (toward south wall) and faces north.
        Its right side is east.

    BEHIND:
        Speaker is north of listener and faces south.
        Its right side is west.

    LEFT:
        Speaker is west of listener and faces east.
        Its right side is south.

    RIGHT:
        Speaker is east of listener and faces west.
        Its right side is north.
    """

    if (
        speaker_position
        == SpeakerPositionRelativeToListener.FRONT
    ):
        return "east"

    if (
        speaker_position
        == SpeakerPositionRelativeToListener.BEHIND
    ):
        return "west"

    if (
        speaker_position
        == SpeakerPositionRelativeToListener.LEFT
    ):
        return "south"

    if (
        speaker_position
        == SpeakerPositionRelativeToListener.RIGHT
    ):
        return "north"

    raise ValueError(
        f"Unsupported speaker position: {speaker_position}"
    )


def _get_wall_area(
    wall_name: str,
    room_input: RoomFormInput,
) -> float:
    if wall_name in {"north", "south"}:
        return (
            room_input.length_m
            * room_input.height_m
        )

    if wall_name in {"east", "west"}:
        return (
            room_input.width_m
            * room_input.height_m
        )

    raise ValueError(
        f"Unsupported wall name: {wall_name}"
    )