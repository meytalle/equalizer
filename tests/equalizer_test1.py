
from app.audio_processor import process_audio
from app.configs.app_config import ASSETS_DIR, OUTPUT_DIR
from app.validation import EXPECTED_FREQUENCY_BANDS


def run_example():
    result = process_audio(
        audio_file=str(ASSETS_DIR / "sample.mp4"),
        frequency_changes=[
            {
                "min_hz": min_hz,
                "max_hz": max_hz,
                "min_gain_db": 0,
                "max_gain_db": 0,
            }
            for min_hz, max_hz in EXPECTED_FREQUENCY_BANDS
        ],
        output_file=str(OUTPUT_DIR / "room_simulation.mp4"),
    )

    print(result)
    return result
