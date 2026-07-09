import logging
import uuid

import gradio as gr

from app.configs.app_config import PASSWORD_KEY, USERNAME_KEY
from app.logging_config import configure_logging, request_logger
from app.pipeline import process_room_description


configure_logging()
logger = logging.getLogger(__name__)


def chat(message: str, history: list):
    request_id = uuid.uuid4().hex
    log = request_logger(logger, request_id)

    log.info("request_started user_input=%r", message)
    yield "Estimating room response and processing audio..."

    try:
        output_file = process_room_description(
            room_description=message,
            request_id=request_id,
        )
    except Exception as error:
        log.exception("request_failed error=%r", error)
        yield f"Error: {error}"
        return

    log.info("audio_response_sent output_file=%s", output_file)
    yield gr.ChatMessage(
        role="assistant",
        content=gr.Audio(
            value=output_file,
            label="Equalized audio",
        ),
    )


demo = gr.ChatInterface(
    fn=chat,
    title="room-audio-simulator",
    description=(
        "Describe your room and loudspeaker setup. "
        "The application estimates the room response "
        "and returns adjusted audio."
    ),
)


def main() -> None:
    auth = (
        (USERNAME_KEY, PASSWORD_KEY)
        if USERNAME_KEY and PASSWORD_KEY
        else None
    )

    demo.launch(auth=auth)


if __name__ == "__main__":
    main()