import json

from openai import OpenAI

from app.config import MODEL
from app.prompts import SYSTEM_MESSAGE
from app.validation import validate_frequency_changes


def get_frequency_changes(
    room_description: str,
) -> list[dict]:
    # Created here (not at import time) so the module can be imported without a key.
    client = OpenAI()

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
