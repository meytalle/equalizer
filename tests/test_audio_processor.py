from app.audio_processor import process_audio
from app.frequency_changes_service import _average_frequency_changes
from app.validation import EXPECTED_FREQUENCY_BANDS


def _frequency_changes(min_gain_db: float, max_gain_db: float):
    return [
        {
            "min_hz": min_hz,
            "max_hz": max_hz,
            "min_gain_db": min_gain_db,
            "max_gain_db": max_gain_db,
        }
        for min_hz, max_hz in EXPECTED_FREQUENCY_BANDS
    ]


def test_process_audio_accepts_averaged_frequency_changes(monkeypatch):
    captured_command = {}

    def fake_run(command, check, capture_output, text):
        captured_command["command"] = command

    first = _frequency_changes(min_gain_db=-4.0, max_gain_db=2.0)
    second = _frequency_changes(min_gain_db=-2.0, max_gain_db=6.0)
    averaged = _average_frequency_changes(first, second)

    monkeypatch.setattr("app.audio_processor.subprocess.run", fake_run)

    result = process_audio(
        audio_file="input.mp4",
        frequency_changes=averaged,
        output_file="output.mp4",
    )

    assert result == "output.mp4"

    command = captured_command["command"]
    filter_complex = command[command.index("-filter_complex") + 1]

    assert "acrossover=split='30 60 120 250 625 1000 2500 4000 7000 10000 17000'" in filter_complex
    assert "amix=inputs=12" in filter_complex
    assert "volume=0.5dB" in filter_complex
