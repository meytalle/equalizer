import json
import logging

from openai import OpenAI

from app.configs.app_config import MODEL
from app.logging_config import request_logger
from app.prompts import SYSTEM_MESSAGE
from app.validation import validate_frequency_changes


logger = logging.getLogger(__name__)


def _infer_frequency_changes(
    client: OpenAI,
    room_description: str,
) -> list[dict]:
    completion = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_MESSAGE,
            },
            {
                "role": "user",
                "content": room_description,
            },
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )

    content = completion.choices[0].message.content

    if not content:
        raise RuntimeError("The model returned an empty response.")

    data = json.loads(content)
    frequency_changes = data["frequency_changes"]
    validate_frequency_changes(frequency_changes)

    return frequency_changes


def _average_frequency_changes(
    first_frequency_changes: list[dict],
    second_frequency_changes: list[dict],
) -> list[dict]:
    averaged_frequency_changes = []

    for first_band, second_band in zip(
        first_frequency_changes,
        second_frequency_changes,
    ):
        averaged_frequency_changes.append(
            {
                "min_hz": first_band["min_hz"],
                "max_hz": first_band["max_hz"],
                "min_gain_db": (
                    first_band["min_gain_db"]
                    + second_band["min_gain_db"]
                )
                / 2,
                "max_gain_db": (
                    first_band["max_gain_db"]
                    + second_band["max_gain_db"]
                )
                / 2,
            }
        )

    validate_frequency_changes(averaged_frequency_changes)

    return averaged_frequency_changes


def get_frequency_changes(
    room_description: str,
    request_id: str = "-",
) -> list[dict]:
    log = request_logger(logger, request_id)

    # Created here (not at import time) so the module can be imported without a key.
    client = OpenAI()

    try:
        first_frequency_changes = _infer_frequency_changes(
            client=client,
            room_description=room_description,
        )
        second_frequency_changes = _infer_frequency_changes(
            client=client,
            room_description=room_description,
        )
    except Exception:
        log.exception("frequency_estimation_failed")
        raise

    try:
        averaged_frequency_changes = _average_frequency_changes(
            first_frequency_changes=first_frequency_changes,
            second_frequency_changes=second_frequency_changes,
        )
    except Exception:
        log.exception("average_frequency_validation_failed")
        raise

    log.info(
        "average_frequency_changes=%s",
        json.dumps(averaged_frequency_changes, ensure_ascii=False),
    )

    return averaged_frequency_changes
