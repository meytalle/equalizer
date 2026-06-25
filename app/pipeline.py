from app.config import ASSETS_DIR, OUTPUT_DIR
from app.frequency_changes_service import get_frequency_changes
from app.audio_processor import process_audio


def process_room_description(
    room_description: str,
    audio_file: str = "sample.mp4",
    output_file: str = "room_simulation.mp4",
) -> str:
    frequency_changes = get_frequency_changes(room_description)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    input_path = ASSETS_DIR / audio_file
    output_path = OUTPUT_DIR / output_file

    return process_audio(
        audio_file=str(input_path),
        frequency_changes=frequency_changes,
        output_file=str(output_path),
    )
