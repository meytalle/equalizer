import json
import logging

from openai import OpenAI
from pyroomacoustics.parameters import materials_absorption_table

from app.configs.app_config import MODEL
from app.helpers.material_resolver import (
    SOFA_HEIGHT_M,
    SOFA_WIDTH_PER_SEAT_M,
    MaterialResolver,
    _get_speaker_right_wall,
)
from app.logging_config import request_logger
from app.models.entities import SpeakerPositionRelativeToListener
from app.models.room_input import Position3D, RoomFormInput
from app.models.simulation_plan import AcousticSimulationPlan

DEFAULT_LISTENER_HEIGHT_M = 1.2
DEFAULT_SPEAKER_HEIGHT_M = 1.0
MIN_WALL_CLEARANCE_M = 0.1

logger = logging.getLogger(__name__)


def _material_mapping_lines() -> str:
    return "\n".join(
        f'- "{material_type.value}" -> "{material_name}"'
        for material_type, material_name in (
            MaterialResolver._MATERIAL_MAPPING.items()
        )
    )


def _valid_material_names_lines() -> str:
    return "\n".join(
        f'- "{name}"'
        for name in sorted(materials_absorption_table.keys())
    )


def build_system_message() -> str:
    return f"""
You are an expert in room acoustics and in the pyroomacoustics Python library.

Your task: receive a validated room form input (JSON) and map it into a complete,
physically consistent pyroomacoustics ShoeBox simulation plan. Your output is passed
directly to code that builds the simulation, so it must be exact, deterministic, and
complete. Given the same input, always produce the same output.

## Coordinate system (pyroomacoustics ShoeBox)

- The room is a box: p = [length_m, width_m, height_m].
- x axis: 0..length_m. Wall "west" is at x=0, wall "east" is at x=length_m.
- y axis: 0..width_m. Wall "south" is at y=0, wall "north" is at y=width_m.
- z axis: 0..height_m. "floor" is at z=0, "ceiling" is at z=height_m.

## Default constants (use them exactly as described)

- DEFAULT_LISTENER_HEIGHT_M = {DEFAULT_LISTENER_HEIGHT_M}:
  listener ear height. Use z = min(DEFAULT_LISTENER_HEIGHT_M, height_m - {MIN_WALL_CLEARANCE_M}).
- DEFAULT_SPEAKER_HEIGHT_M = {DEFAULT_SPEAKER_HEIGHT_M}:
  speaker height. Use z = min(DEFAULT_SPEAKER_HEIGHT_M, height_m - {MIN_WALL_CLEARANCE_M}).
- SOFA_WIDTH_PER_SEAT_M = {SOFA_WIDTH_PER_SEAT_M}:
  each sofa seat is this wide. Sofa width = min(sofa_seats * SOFA_WIDTH_PER_SEAT_M, length_m).
- SOFA_HEIGHT_M = {SOFA_HEIGHT_M}: sofa back height used for its wall coverage.
- SOFA_MATERIAL_NAME = "{MaterialResolver.SOFA_MATERIAL_NAME}": material for the sofa overlay.
- GLASS_MATERIAL_NAME = "{MaterialResolver.GLASS_MATERIAL_NAME}": material for the window overlay.
- MIN_WALL_CLEARANCE_M = {MIN_WALL_CLEARANCE_M}:
  listener and speaker must be at least this far from every wall, floor, and ceiling.

## Positioning rules

- listener_position and speaker_position are pre-computed in the input.
- The listener is always at the room center, facing the speaker.
- Default layout (speaker "front" / מלפנים): speaker is south of the listener
  (toward the south wall, low y), facing north. Listener faces south toward
  the speaker.
- FRONT / BEHIND use the width axis (y). LEFT / RIGHT use the length axis (x).
- Copy listener_position and speaker_position from the input exactly. Do not
  recalculate them.

## Surface material rules

Map each form material to a pyroomacoustics material database name. First use this
exact mapping table (form value -> pyroomacoustics name), taken from the application's
MaterialResolver class:

{_material_mapping_lines()}

If a form value is not in the table, choose the closest acoustic match from the valid
names list below and record your choice as a string in "assumptions".

You may ONLY use material names from this list (any other name is rejected):

{_valid_material_names_lines()}

Surface construction:
- All four walls ("west", "east", "south", "north") start from wall_material.
- "floor" uses floor_material. "ceiling" uses ceiling_material.
- Glass window: if "glass_coverage_ratio" is present in the input and > 0, add an
  overlay on the wall named by "glass_window_wall" with material GLASS_MATERIAL_NAME
  and coverage_ratio = the exact value of "glass_coverage_ratio" from the input.
  Do not recompute it.
- Sofa: if "sofa_coverage_ratio" is present in the input and > 0, add an overlay on
  "north" with material SOFA_MATERIAL_NAME and coverage_ratio = the exact value of
  "sofa_coverage_ratio" from the input. Do not recompute it.
- Surfaces without overlays get "overlays": [].

## Response format

Return valid JSON only. No Markdown, no code fences, no text outside the JSON object.
Use exactly this structure:

{{
  "room_dimensions": {{ "length_m": 0.0, "width_m": 0.0, "height_m": 0.0 }},
  "surfaces": {{
    "west":    {{ "base_material_name": "...", "overlays": [] }},
    "east":    {{ "base_material_name": "...", "overlays": [
      {{ "material_name": "...", "coverage_ratio": 0.0, "description": "..." }}
    ] }},
    "south":   {{ "base_material_name": "...", "overlays": [] }},
    "north":   {{ "base_material_name": "...", "overlays": [] }},
    "floor":   {{ "base_material_name": "...", "overlays": [] }},
    "ceiling": {{ "base_material_name": "...", "overlays": [] }}
  }},
  "listener_position": {{ "x_m": 0.0, "y_m": 0.0, "z_m": 0.0 }},
  "speaker_position": {{ "x_m": 0.0, "y_m": 0.0, "z_m": 0.0 }},
  "assumptions": ["..."]
}}

Rules:
- room_dimensions must copy length_m, width_m, height_m from the input unchanged.
- All numbers are plain JSON numbers (no units, no strings).
- All six surfaces are always present.
- coverage_ratio is between 0.0 and 1.0.
- Both positions must be strictly inside the room with MIN_WALL_CLEARANCE_M clearance.
- "assumptions" lists every deviation or judgment call you made; use [] if none.
"""


def _validate_material_names(
    plan: AcousticSimulationPlan,
) -> None:
    valid_names = set(materials_absorption_table.keys())

    surfaces = plan.surfaces.model_dump()

    for surface_name, surface in surfaces.items():
        base_name = surface["base_material_name"]

        if base_name not in valid_names:
            raise ValueError(
                f"Surface '{surface_name}' uses unknown "
                f"pyroomacoustics material: '{base_name}'"
            )

        for overlay in surface["overlays"]:
            overlay_name = overlay["material_name"]

            if overlay_name not in valid_names:
                raise ValueError(
                    f"Overlay on surface '{surface_name}' uses unknown "
                    f"pyroomacoustics material: '{overlay_name}'"
                )


def _precompute_overlays(room_input: RoomFormInput) -> dict:
    """
    Compute sofa and glass coverage ratios from the room form input.
    These values are passed verbatim to the LLM so it never needs to
    do the arithmetic itself.
    """
    result: dict = {}

    if room_input.sofa_seats > 0:
        sofa_width_m = room_input.sofa_seats * SOFA_WIDTH_PER_SEAT_M
        if sofa_width_m > room_input.length_m:
            raise ValueError(
                f"Sofa width ({sofa_width_m:.2f} m) exceeds room length "
                f"({room_input.length_m:.2f} m). "
                f"Reduce the number of seats or increase the room length."
            )
        north_wall_area_m2 = room_input.length_m * room_input.height_m
        result["sofa_coverage_ratio"] = round(
            (sofa_width_m * SOFA_HEIGHT_M) / north_wall_area_m2,
            4,
        )

    if room_input.glass_window_area_m2 > 0:
        window_wall = _get_speaker_right_wall(
            room_input.speaker_position_relative_to_listener
        )
        if window_wall in {"north", "south"}:
            wall_area_m2 = room_input.length_m * room_input.height_m
        else:
            wall_area_m2 = room_input.width_m * room_input.height_m
        if room_input.glass_window_area_m2 > wall_area_m2:
            raise ValueError(
                f"Glass window area ({room_input.glass_window_area_m2:.2f} m²) "
                f"exceeds the {window_wall} wall area ({wall_area_m2:.2f} m²). "
                f"Reduce the window area."
            )
        result["glass_window_wall"] = window_wall
        result["glass_coverage_ratio"] = round(
            room_input.glass_window_area_m2 / wall_area_m2,
            4,
        )

    return result


def _compute_positions(
    room_input: RoomFormInput,
) -> tuple[Position3D, Position3D, list[str]]:
    """
    Listener is fixed at the room center, facing the speaker.

    Room orientation:
    - FRONT / BEHIND use the width axis (y): south / north.
    - LEFT / RIGHT use the length axis (x): west / east.

    Default "front" (מלפנים): speaker south of listener (toward south wall),
    facing north. Listener faces south toward the speaker.
    """
    length_m = room_input.length_m
    width_m = room_input.width_m
    height_m = room_input.height_m
    clearance = MIN_WALL_CLEARANCE_M

    listener = Position3D(
        x_m=length_m / 2,
        y_m=width_m / 2,
        z_m=min(
            DEFAULT_LISTENER_HEIGHT_M,
            height_m - clearance,
        ),
    )

    distance_m = room_input.listening_distance_m
    direction = (
        room_input
        .speaker_position_relative_to_listener
    )

    if direction == SpeakerPositionRelativeToListener.FRONT:
        speaker_x = listener.x_m
        speaker_y = listener.y_m - distance_m

    elif direction == SpeakerPositionRelativeToListener.BEHIND:
        speaker_x = listener.x_m
        speaker_y = listener.y_m + distance_m

    elif direction == SpeakerPositionRelativeToListener.LEFT:
        speaker_x = listener.x_m - distance_m
        speaker_y = listener.y_m

    elif direction == SpeakerPositionRelativeToListener.RIGHT:
        speaker_x = listener.x_m + distance_m
        speaker_y = listener.y_m

    else:
        raise ValueError(
            f"Unsupported speaker position relative to listener: {direction}"
        )

    speaker_x = max(clearance, min(length_m - clearance, speaker_x))
    speaker_y = max(clearance, min(width_m - clearance, speaker_y))

    assumptions: list[str] = []
    actual_distance_m = (
        (speaker_x - listener.x_m) ** 2
        + (speaker_y - listener.y_m) ** 2
    ) ** 0.5

    if abs(actual_distance_m - distance_m) > 0.01:
        assumptions.append(
            f"Requested listening distance {distance_m:.2f} m adjusted to "
            f"{actual_distance_m:.2f} m to keep the speaker inside the room "
            f"with {clearance} m wall clearance."
        )

    speaker = Position3D(
        x_m=speaker_x,
        y_m=speaker_y,
        z_m=min(
            DEFAULT_SPEAKER_HEIGHT_M,
            height_m - clearance,
        ),
    )

    return listener, speaker, assumptions

    
def get_simulation_plan(
    room_input: RoomFormInput,
    request_id: str = "-",
) -> AcousticSimulationPlan:
    log = request_logger(logger, request_id)

    # Pre-compute values the LLM must not guess: overlays and positions.
    precomputed = _precompute_overlays(room_input)
    listener_position, speaker_position, position_assumptions = (
        _compute_positions(room_input)
    )
    user_payload = json.loads(room_input.model_dump_json())
    user_payload.update(precomputed)
    user_payload["listener_position"] = (
        listener_position.model_dump()
    )
    user_payload["speaker_position"] = (
        speaker_position.model_dump()
    )

    # Created here (not at import time) so the module can be imported without a key.
    client = OpenAI()

    try:
        completion = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": build_system_message(),
                },
                {
                    "role": "user",
                    "content": json.dumps(user_payload),
                },
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
    except Exception:
        log.exception("simulation_plan_llm_call_failed")
        raise

    content = completion.choices[0].message.content

    print(
        f"request_id={request_id} llm_simulation_plan_response={content}",
        flush=True,
    )
    log.info(
        "llm_simulation_plan_response=%s",
        content,
    )

    if not content:
        log.error("simulation_plan_empty_response")
        raise RuntimeError("The model returned an empty simulation plan.")

    try:
        plan = AcousticSimulationPlan.model_validate(
            json.loads(content)
        )
        _validate_material_names(plan)
    except Exception:
        log.exception(
            "simulation_plan_validation_failed raw_response=%r",
            content,
        )
        raise

    # Code-computed positions are the source of truth, not the LLM output.
    plan = plan.model_copy(
        update={
            "listener_position": listener_position,
            "speaker_position": speaker_position,
            "assumptions": position_assumptions + [
                assumption
                for assumption in plan.assumptions
                if assumption not in position_assumptions
            ],
        }
    )

    log.info(
        "simulation_plan_created plan=%s",
        plan.model_dump_json(),
    )

    return plan
