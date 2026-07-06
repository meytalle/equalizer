import gradio as gr

from app.config import PASSWORD_KEY, USERNAME_KEY
from app.pipeline import process_room_description


def chat(message: str, history: list):
    yield "Estimating room response and processing audio..."

    try:
        output_file = process_room_description(message)
    except Exception as error:
        yield f"Error: {error}"
        return

    yield gr.ChatMessage(
        role="assistant",
        content=gr.Audio(
            value=output_file,
            label="Equalized audio",
        ),
    )


demo = gr.ChatInterface(
    fn=chat,
    title="My Equalizer",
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