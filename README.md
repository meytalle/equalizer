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
# Room Audio Simulator

A Gradio app that simulates how a room colors sound from a loudspeaker setup.
You fill in room dimensions and materials; an LLM maps the inputs into a
pyroomacoustics simulation plan, the app computes per-band gains from a room
impulse response, and ffmpeg applies those gains to a sample audio file.

## How it works

```
Gradio form ──► RoomFormInput
                    │
                    ▼
        LLM (room_simulation_plan_service) ──► AcousticSimulationPlan
                    │
                    ▼
        pyroomacoustics (acustic_bands_calculation_service) ──► band gains
                    │
                    ▼
        ffmpeg EQ (audio_processor) ──► room_simulation.mp4
                    │
                    ▼
        frequency table + room diagram + audio players
```

## Project layout

| Path | Responsibility |
| --- | --- |
| `app.py` | Gradio form UI and CLI entry point |
| `app/services/room_simulation_plan_service.py` | LLM mapping to `AcousticSimulationPlan` |
| `app/services/acustic_bands_calculation_service.py` | pyroomacoustics RIR and band gain calculation |
| `app/services/frequency_changes_service.py` | Legacy text-to-bands LLM path (chat pipeline) |
| `app/helpers/room_diagram_generator.py` | 3D room diagram image |
| `app/helpers/material_resolver.py` | Material mapping and surface overlays |
| `app/models/` | `RoomFormInput`, `AcousticSimulationPlan`, enums |
| `app/configs/` | App and acoustic simulation configuration |
| `app/audio_processor.py` | ffmpeg band equalization |
| `app/pipeline.py` | Legacy chat pipeline orchestration |
| `app/main.py` | Legacy Gradio chat UI |

## Requirements

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/) (local development)
- [ffmpeg](https://ffmpeg.org/) on `PATH`
- OpenAI API key

## Setup

```bash
uv sync
cp .env.example .env   # add OPENAI_API_KEY
```

## Run

Gradio form UI (current app):

```bash
uv run python app.py
```

Legacy chat UI:

```bash
uv run python -m app.main
```

CLI (no UI):

```bash
uv run python app.py --cli
```

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `OPENAI_API_KEY` | (required) | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4.1` | Chat model for simulation plan |
| `USERNAME_KEY` | — | Optional Gradio basic auth username |
| `PASSWORD_KEY` | — | Optional Gradio basic auth password |
