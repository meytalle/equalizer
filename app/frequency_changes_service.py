import json

from openai import OpenAI

from app.config import MODEL
from app.prompts import SYSTEM_MESSAGE
from app.validation import validate_frequency_changes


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

    print(f"completion.model: {completion.model}")
    print(f"completion.system_fingerprint: {completion.system_fingerprint}")
    print(f"completion.id: {completion.id}")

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


def _print_frequency_changes(
    label: str,
    frequency_changes: list[dict],
) -> None:
    print(
        f"{label}:\n"
        + json.dumps(frequency_changes, indent=2, ensure_ascii=False)
    )


def get_frequency_changes(
    room_description: str,
) -> list[dict]:
    # Created here (not at import time) so the module can be imported without a key.
    client = OpenAI()

    first_frequency_changes = _infer_frequency_changes(
        client=client,
        room_description=room_description,
    )
    second_frequency_changes = _infer_frequency_changes(
        client=client,
        room_description=room_description,
    )
    averaged_frequency_changes = _average_frequency_changes(
        first_frequency_changes=first_frequency_changes,
        second_frequency_changes=second_frequency_changes,
    )

    _print_frequency_changes(
        "First model frequency changes",
        first_frequency_changes,
    )
    _print_frequency_changes(
        "Second model frequency changes",
        second_frequency_changes,
    )
    _print_frequency_changes(
        "Averaged frequency changes",
        averaged_frequency_changes,
    )

    return averaged_frequency_changes
