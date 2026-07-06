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


def test_average_frequency_changes_averages_gain_values():
    first = _frequency_changes(min_gain_db=-4.0, max_gain_db=2.0)
    second = _frequency_changes(min_gain_db=-2.0, max_gain_db=6.0)

    averaged = _average_frequency_changes(first, second)

    assert len(averaged) == len(EXPECTED_FREQUENCY_BANDS)
    assert averaged[0] == {
        "min_hz": 0,
        "max_hz": 30,
        "min_gain_db": -3.0,
        "max_gain_db": 4.0,
    }
    assert averaged[-1] == {
        "min_hz": 17000,
        "max_hz": 24000,
        "min_gain_db": -3.0,
        "max_gain_db": 4.0,
    }
