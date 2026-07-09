import argparse
import json
import logging
import uuid
import gradio as gr

from app.audio_processor import process_audio
from app.configs.app_config import ASSETS_DIR, OUTPUT_DIR, PASSWORD_KEY, USERNAME_KEY
from app.logging_config import configure_logging, request_logger
from app.models.entities import MaterialType, SpeakerPositionRelativeToListener
from app.models.room_input import RoomFormInput
from app.helpers.room_diagram_generator import generate_room_diagram
from app.services.acustic_bands_calculation_service import (
    AcousticBandCalculationService,
)
from app.services.room_simulation_plan_service import get_simulation_plan

SOURCE_AUDIO_FILE = "sample.mp4"
OUTPUT_AUDIO_FILE = "room_simulation.mp4"
ROOM_DIAGRAM_FILE = "room_diagram.png"


configure_logging()
logger = logging.getLogger(__name__)

MATERIAL_LABELS: dict[str, MaterialType] = {
    "בלוקים": MaterialType.CONCRETE_BLOCK,
    "בטון": MaterialType.ROUGH_CONCRETE,
    "לבנים": MaterialType.BRICK,
    "גבס": MaterialType.PLASTERBOARD,
    "עץ": MaterialType.WOOD,
    "משטח קשיח אחר": MaterialType.UNKNOWN_HARD_SURFACE,
    "קרמיקה / גרניט פורצלן": MaterialType.CERAMIC_TILE,
    "שיש": MaterialType.MARBLE,
    "שטיח מקיר לקיר": MaterialType.CARPET,
}

SPEAKER_POSITION_LABELS: dict[str, SpeakerPositionRelativeToListener] = {
    "מלפנים": SpeakerPositionRelativeToListener.FRONT,
    "משמאל": SpeakerPositionRelativeToListener.LEFT,
    "מימין": SpeakerPositionRelativeToListener.RIGHT,
    "מאחור": SpeakerPositionRelativeToListener.BEHIND,
}

WALL_MATERIAL_OPTIONS = [
    "בלוקים",
    "בטון",
    "לבנים",
    "גבס",
    "עץ",
    "משטח קשיח אחר",
]

FLOOR_MATERIAL_OPTIONS = [
    "קרמיקה / גרניט פורצלן",
    "שיש",
    "עץ",
    "שטיח מקיר לקיר",
    "משטח קשיח אחר",
]

CEILING_MATERIAL_OPTIONS = [
    "גבס",
    "עץ",
    "בטון",
    "משטח קשיח אחר",
]

acoustic_service = AcousticBandCalculationService()


def _calculate_rows(
    room_input: RoomFormInput,
    request_id: str,
    wall_label: str,
    floor_label: str,
    ceiling_label: str,
) -> tuple[list[list[float]], str, str | None]:
    log = request_logger(logger, request_id)

    simulation_plan = get_simulation_plan(
        room_input=room_input,
        request_id=request_id,
    )

    diagram_path: str | None = None
    try:
        diagram_path = generate_room_diagram(
            plan=simulation_plan,
            room_input=room_input,
            output_path=OUTPUT_DIR / ROOM_DIAGRAM_FILE,
            wall_label=wall_label,
            floor_label=floor_label,
            ceiling_label=ceiling_label,
        )
        log.info("room_diagram_created output_file=%s", diagram_path)
    except Exception:
        log.exception("room_diagram_failed")

    frequency_bands = acoustic_service.calculate(
        simulation_plan,
        request_id=request_id,
    )
    rows = [
        [
            band.min_hz,
            band.max_hz,
            round(band.gain_db, 3),
        ]
        for band in frequency_bands
    ]

    log.info(
        "frequency_bands_calculated bands=%s",
        [band.model_dump() for band in frequency_bands],
    )

    # Convert to the dict structure process_audio expects.
    # Setting min == max == gain_db applies the room coloring as-is
    # (simulation mode: audio sounds like it's playing in this room).
    frequency_changes = [
        {
            "min_hz": band.min_hz,
            "max_hz": band.max_hz,
            "min_gain_db": band.gain_db,
            "max_gain_db": band.gain_db,
        }
        for band in frequency_bands
    ]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    input_path = ASSETS_DIR / SOURCE_AUDIO_FILE
    output_path = OUTPUT_DIR / OUTPUT_AUDIO_FILE

    if not input_path.exists():
        log.error("input_audio_missing input_file=%s", input_path)
        raise FileNotFoundError(
            f"Input audio file not found: {input_path}"
        )

    processed_file = process_audio(
        audio_file=str(input_path),
        frequency_changes=frequency_changes,
        output_file=str(output_path),
        request_id=request_id,
    )

    if not output_path.exists():
        log.error("output_audio_missing output_file=%s", output_path)
        raise RuntimeError(
            f"Output audio file was not created: {output_path}"
        )

    log.info("output_audio_created output_file=%s", processed_file)
    return rows, processed_file, diagram_path


def calculate_frequency_bands(
    length_m: float,
    width_m: float,
    height_m: float,
    wall_material: str,
    floor_material: str,
    ceiling_material: str,
    glass_window_area_m2: float,
    sofa_seats: int,
    listening_distance_m: float,
    speaker_position_relative_to_listener: str,
) -> tuple[str, str | None, str | None, str | None, list[list[float]]]:
    request_id = uuid.uuid4().hex
    log = request_logger(logger, request_id)
    print(
        json.dumps(
            {
                "request_id": request_id,
                "length_m": length_m,
                "width_m": width_m,
                "height_m": height_m,
                "wall_material": wall_material,
                "floor_material": floor_material,
                "ceiling_material": ceiling_material,
                "glass_window_area_m2": glass_window_area_m2,
                "sofa_seats": sofa_seats,
                "listening_distance_m": listening_distance_m,
                "speaker_position_relative_to_listener": (
                    speaker_position_relative_to_listener
                ),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )

    source_path = ASSETS_DIR / SOURCE_AUDIO_FILE

    try:
        room_input = RoomFormInput(
            length_m=length_m,
            width_m=width_m,
            height_m=height_m,
            wall_material=MATERIAL_LABELS[wall_material],
            floor_material=MATERIAL_LABELS[floor_material],
            ceiling_material=MATERIAL_LABELS[ceiling_material],
            glass_window_area_m2=glass_window_area_m2,
            sofa_seats=int(sofa_seats),
            listening_distance_m=listening_distance_m,
            speaker_position_relative_to_listener=(
                SPEAKER_POSITION_LABELS[
                    speaker_position_relative_to_listener
                ]
            ),
        )
        log.info(
            "room_form_submitted room_input=%s",
            room_input.model_dump_json(),
        )

        rows, output_path, diagram_path = _calculate_rows(
            room_input=room_input,
            request_id=request_id,
            wall_label=wall_material,
            floor_label=floor_material,
            ceiling_label=ceiling_material,
        )
        return (
            f"החישוב הושלם בהצלחה. request_id={request_id}",
            diagram_path,
            str(source_path) if source_path.exists() else None,
            output_path,
            rows,
        )
    except Exception as error:
        log.exception("frequency_bands_calculation_failed")
        return (
            f"שגיאה בחישוב. request_id={request_id}. {error}",
            None,
            str(source_path) if source_path.exists() else None,
            None,
            [],
        )


with gr.Blocks(
    title="room-audio-simulator",
    css="body { direction: rtl; }",
) as demo:
    gr.Markdown(
        "# Room Audio Simulator\n"
        "הזן את נתוני החדר כדי לחשב שינויי תדרים."
    )

    with gr.Group():
        gr.Markdown("## מידות החדר")
        with gr.Row():
            length_m = gr.Number(
                label="אורך החדר (מטר)",
                value=10.0,
                minimum=0.1,
            )
            width_m = gr.Number(
                label="רוחב החדר (מטר)",
                value=6.0,
                minimum=0.1,
            )
            height_m = gr.Number(
                label="גובה התקרה (מטר)",
                value=2.6,
                minimum=0.1,
            )

    with gr.Group():
        gr.Markdown("## חומרים")
        with gr.Row():
            wall_material = gr.Dropdown(
                label="חומר הקירות",
                choices=WALL_MATERIAL_OPTIONS,
                value="בלוקים",
            )
            floor_material = gr.Dropdown(
                label="חומר הרצפה",
                choices=FLOOR_MATERIAL_OPTIONS,
                value="קרמיקה / גרניט פורצלן",
            )
            ceiling_material = gr.Dropdown(
                label="חומר התקרה",
                choices=CEILING_MATERIAL_OPTIONS,
                value="בטון",
            )

    with gr.Row():
        glass_window_area_m2 = gr.Number(
            label="שטח חלונות הזכוכית בחדר (מ״ר)",
            value=6.0,
            minimum=0.0,
        )
        sofa_seats = gr.Number(
            label="מספר מקומות ישיבה בספה",
            minimum=0,
            value=5,
        )

    with gr.Row():
        listening_distance_m = gr.Number(
            label="מרחק ההאזנה מהרמקול (מטר)",
            value=4.0,
            minimum=0.1,
        )
        speaker_position_relative_to_listener = gr.Dropdown(
            label="מיקום הרמקול ביחס למקום ההאזנה",
            choices=list(SPEAKER_POSITION_LABELS.keys()),
            value="מלפנים",
        )

    submit_button = gr.Button("חשב שינויי תדרים", variant="primary")
    status = gr.Textbox(label="סטטוס", interactive=False)
    room_diagram = gr.Image(
        label="תרשים החדר",
        interactive=False,
    )

    with gr.Row():
        source_audio = gr.Audio(
            label="קובץ מקור (sample.mp4)",
            interactive=False,
        )
        output_audio = gr.Audio(
            label="סימולציית החדר (room_simulation.mp4)",
            interactive=False,
        )

    frequency_table = gr.Dataframe(
        headers=[
            "min_hz",
            "max_hz",
            "gain_db",
        ],
        label="תוצאות תחומי התדרים",
        interactive=False,
    )

    submit_button.click(
        fn=calculate_frequency_bands,
        inputs=[
            length_m,
            width_m,
            height_m,
            wall_material,
            floor_material,
            ceiling_material,
            glass_window_area_m2,
            sofa_seats,
            listening_distance_m,
            speaker_position_relative_to_listener,
        ],
        outputs=[
            status,
            room_diagram,
            source_audio,
            output_audio,
            frequency_table,
        ],
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run the room acoustic frequency-band calculator "
            "or launch the Gradio app."
        )
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run one acoustic calculation and print JSON instead of launching Gradio.",
    )
    parser.add_argument("--length-m", type=float, default=5.0)
    parser.add_argument("--width-m", type=float, default=4.0)
    parser.add_argument("--height-m", type=float, default=2.6)
    parser.add_argument(
        "--wall-material",
        choices=[
            material.value
            for material in MaterialType
        ],
        default=MaterialType.CONCRETE_BLOCK.value,
    )
    parser.add_argument(
        "--floor-material",
        choices=[
            material.value
            for material in MaterialType
        ],
        default=MaterialType.CERAMIC_TILE.value,
    )
    parser.add_argument(
        "--ceiling-material",
        choices=[
            material.value
            for material in MaterialType
        ],
        default=MaterialType.PLASTERBOARD.value,
    )
    parser.add_argument(
        "--glass-window-area-m2",
        type=float,
        default=0.0,
    )
    parser.add_argument(
        "--sofa-seats",
        type=int,
        default=3,
    )
    parser.add_argument(
        "--listening-distance-m",
        type=float,
        default=2.0,
    )
    parser.add_argument(
        "--speaker-position-relative-to-listener",
        choices=[
            position.value
            for position in SpeakerPositionRelativeToListener
        ],
        default=SpeakerPositionRelativeToListener.FRONT.value,
    )
    return parser


def _run_cli(args: argparse.Namespace) -> None:
    request_id = uuid.uuid4().hex
    log = request_logger(logger, request_id)
    room_input = RoomFormInput(
        length_m=args.length_m,
        width_m=args.width_m,
        height_m=args.height_m,
        wall_material=MaterialType(args.wall_material),
        floor_material=MaterialType(args.floor_material),
        ceiling_material=MaterialType(args.ceiling_material),
        glass_window_area_m2=args.glass_window_area_m2,
        sofa_seats=args.sofa_seats,
        listening_distance_m=args.listening_distance_m,
        speaker_position_relative_to_listener=(
            SpeakerPositionRelativeToListener(
                args.speaker_position_relative_to_listener
            )
        ),
    )
    log.info(
        "room_cli_submitted room_input=%s",
        room_input.model_dump_json(),
    )

    rows, output_path, diagram_path = _calculate_rows(
        room_input=room_input,
        request_id=request_id,
        wall_label=args.wall_material,
        floor_label=args.floor_material,
        ceiling_label=args.ceiling_material,
    )
    print(
        json.dumps(
            {
                "request_id": request_id,
                "output_file": output_path,
                "diagram_file": diagram_path,
                "frequency_bands": [
                    {
                        "min_hz": row[0],
                        "max_hz": row[1],
                        "gain_db": row[2],
                    }
                    for row in rows
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main(argv: list[str] | None = None) -> None:
    args = _build_parser().parse_args(argv)
    if args.cli:
        _run_cli(args)
        return

    auth = (
        (USERNAME_KEY, PASSWORD_KEY)
        if USERNAME_KEY and PASSWORD_KEY
        else None
    )

    demo.launch(auth=auth)


if __name__ == "__main__":
    main()
