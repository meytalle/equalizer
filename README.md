---
title: Room Audio Simulator
emoji: 🐨
colorFrom: indigo
colorTo: purple
sdk: gradio
sdk_version: 6.19.0
python_version: '3.13'
app_file: app.py
pinned: false
short_description: room-audio-simulator
---
# Equalizer

A small AI backend that estimates how a room colors the sound of a loudspeaker
setup and applies a corrective equalization to an audio file.

You describe your room and speakers in natural language. An LLM estimates the
room-induced gain change per frequency band, and `ffmpeg` applies those gains to
the audio. A Gradio chat UI ties it together.

## How it works

```
user text ──► LLM (frequency_changes_service) ──► validated bands (validation)
                                                        │
                                                        ▼
                                          ffmpeg filter graph (audio_processor)
                                                        │
                                                        ▼
                                              equalized audio file ──► Gradio UI
```

## Project layout

| Path                                   | Responsibility                                    |
| -------------------------------------- | ------------------------------------------------- |
| `app/main.py`                          | Gradio chat UI / app entry point                  |
| `app/pipeline.py`                      | Orchestrates text -> LLM -> validation -> audio   |
| `app/frequency_changes_service.py`     | Calls the LLM and returns the frequency bands     |
| `app/validation.py`                    | Validates the band structure returned by the LLM  |
| `app/audio_processor.py`               | Builds and runs the `ffmpeg` equalization command |
| `app/prompts.py`                       | System prompt for the model                       |
| `app/config.py`                        | Environment / configuration loading               |

## Requirements

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/)
- [ffmpeg](https://ffmpeg.org/) available on your `PATH`
- An OpenAI API key

## Setup

```bash
uv sync
cp .env.example .env   # then edit .env and add your OPENAI_API_KEY
```

## Run

```bash
uv run python -m app.main
```

Then open the local URL that Gradio prints, describe your room, and the app
returns the equalized audio.

## Configuration

| Variable         | Default   | Description                  |
| ---------------- | --------- | ---------------------------- |
| `OPENAI_API_KEY` | (required) | OpenAI API key.             |
| `OPENAI_MODEL`   | `gpt-4.1` | Chat model used for estimates. |
