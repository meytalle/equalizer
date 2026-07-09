from pydantic import BaseModel
from app.models.entities import FrequencyBand


class AcousticSimulationConfig(BaseModel):
    sample_rate_hz: int = 48_000

    max_order: int = 8

    fft_size: int = 65_536

    air_absorption: bool = True

    min_gain_db: float = -12.0
    max_gain_db: float = 12.0


FREQUENCY_BANDS = [
    FrequencyBand(
        min_hz=0,
        max_hz=30,
    ),
    FrequencyBand(
        min_hz=30,
        max_hz=40,
    ),
    FrequencyBand(
        min_hz=40,
        max_hz=60,
    ),
    FrequencyBand(
        min_hz=60,
        max_hz=120,
    ),
    FrequencyBand(
        min_hz=120,
        max_hz=180,
    ),
    FrequencyBand(
        min_hz=180,
        max_hz=350,
    ),
    FrequencyBand(
        min_hz=350,
        max_hz=500,
    ),
    FrequencyBand(
        min_hz=500,
        max_hz=1500,
    ),
    FrequencyBand(
        min_hz=1500,
        max_hz=2000,
    ),
    FrequencyBand(
        min_hz=2000,
        max_hz=3500,
    ),
    FrequencyBand(
        min_hz=3500,
        max_hz=8000,
    ),
    FrequencyBand(
        min_hz=8000,
        max_hz=20000,
    ),
]


DEFAULT_SIMULATION_CONFIG = (
    AcousticSimulationConfig()
)