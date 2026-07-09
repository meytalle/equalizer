import logging
import subprocess

from app.logging_config import request_logger


logger = logging.getLogger(__name__)


def process_audio(
    audio_file: str,
    frequency_changes: list[dict],
    output_file: str,
    request_id: str = "-",
) -> str:
    log = request_logger(logger, request_id)

    bands = sorted(
        frequency_changes,
        key=lambda band: band["min_hz"],
    )

    split_frequencies = " ".join(
        str(band["max_hz"])
        for band in bands[:-1]
    )

    band_labels = "".join(
        f"[band{i}]"
        for i in range(len(bands))
    )

    filters = [
        (
            f"[0:a]acrossover="
            f"split='{split_frequencies}':order=8th"
            f"{band_labels}"
        )
    ]

    changed_labels: list[str] = []

    for index, band in enumerate(bands):
        changed_label = f"changed{index}"
        gain_db = (band["min_gain_db"] + band["max_gain_db"]) / 2

        filters.append(
            f"[band{index}]volume={gain_db}dB"
            f"[{changed_label}]"
        )

        changed_labels.append(f"[{changed_label}]")

    filters.append(
        "".join(changed_labels)
        + f"amix=inputs={len(bands)}:normalize=0,"
        + "alimiter=limit=0.95[audio_out]"
    )

    command = [
        "ffmpeg",
        "-y",
        "-i",
        audio_file,
        "-filter_complex",
        ";".join(filters),
        "-map",
        "0:v?",
        "-map",
        "[audio_out]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "320k",
        output_file,
    ]

    try:
        subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as error:
        log.exception("ffmpeg_missing")
        raise RuntimeError(
            "ffmpeg is not installed or is not on PATH."
        ) from error
    except subprocess.CalledProcessError as error:
        log.error("ffmpeg_failed stderr=%r", error.stderr)
        raise RuntimeError(
            f"ffmpeg failed:\n{error.stderr}"
        ) from error

    log.info("ffmpeg_completed output_file=%s", output_file)
    return output_file