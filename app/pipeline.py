import logging

from app.configs.app_config import ASSETS_DIR, OUTPUT_DIR
from app.services.frequency_changes_service import get_frequency_changes
from app.audio_processor import process_audio
from app.logging_config import request_logger


logger = logging.getLogger(__name__)


def process_room_description(
    room_description: str,
    audio_file: str = "sample.mp4",
    output_file: str = "room_simulation.mp4",
    request_id: str = "-",
) -> str:
    log = request_logger(logger, request_id)

    frequency_changes = get_frequency_changes(
        room_description=room_description,
        request_id=request_id,
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    input_path = ASSETS_DIR / audio_file
    output_path = OUTPUT_DIR / output_file

    if not input_path.exists():
        log.error("input_audio_missing input_file=%s", input_path)
        raise FileNotFoundError(f"Input audio file not found: {input_path}")

    processed_file = process_audio(
        audio_file=str(input_path),
        frequency_changes=frequency_changes,
        output_file=str(output_path),
        request_id=request_id,
    )

    if output_path.exists():
        log.info("output_audio_created output_file=%s", processed_file)
    else:
        log.error("output_audio_missing output_file=%s", output_path)
        raise RuntimeError(f"Output audio file was not created: {output_path}")

    return processed_file
