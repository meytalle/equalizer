
from app.audio_processor import process_audio
from app.config import ASSETS_DIR, OUTPUT_DIR


def run_example():
    result = process_audio(
        audio_file=str(ASSETS_DIR / "sample.mp4"),
        frequency_changes=[
            {
                "min_hz": 30,
                "max_hz": 40,
                "min_gain_db": 0,
                "max_gain_db": 0,
            },
            {
                "min_hz": 40,
                "max_hz": 60,
                "min_gain_db": -1,
                "max_gain_db": -0.5,
            },
            {
                "min_hz": 60,
                "max_hz": 120,
                "min_gain_db": -2,
                "max_gain_db": -3,
            },
            {
                "min_hz": 120,
                "max_hz": 180,
                "min_gain_db": -2,
                "max_gain_db": -1,
            },
            {
                "min_hz": 180,
                "max_hz": 350,
                "min_gain_db": -2,
                "max_gain_db": -1,
            },
            {
                "min_hz": 500,
                "max_hz": 1500,
                "min_gain_db": 0,
                "max_gain_db": -0.5,
            },
            {
                "min_hz": 2000,
                "max_hz": 3500,
                "min_gain_db": -0.5,
                "max_gain_db": -1,
            },
            {
                "min_hz": 4000,
                "max_hz": 8000,
                "min_gain_db": -3,
                "max_gain_db": -2,
            },
            {
                "min_hz": 10000,
                "max_hz": 12000,
                "min_gain_db": -0.5,
                "max_gain_db": -1,
            },
        ],
        output_file=str(OUTPUT_DIR / "room_simulation.mp4"),
    )

    print(result)
    return result
