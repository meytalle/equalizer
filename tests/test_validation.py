import pytest

from app.validation import (
    EXPECTED_FREQUENCY_BANDS,
    validate_frequency_changes,
)


def _valid_frequency_changes():
    return [
        {
            "min_hz": min_hz,
            "max_hz": max_hz,
            "min_gain_db": -1.0,
            "max_gain_db": 1.0,
        }
        for min_hz, max_hz in EXPECTED_FREQUENCY_BANDS
    ]


def test_validate_frequency_changes_accepts_expected_bands():
    validate_frequency_changes(_valid_frequency_changes())


def test_validate_frequency_changes_rejects_missing_band():
    frequency_changes = _valid_frequency_changes()[:-1]

    with pytest.raises(ValueError, match="exactly 12 bands"):
        validate_frequency_changes(frequency_changes)


def test_validate_frequency_changes_rejects_changed_boundary():
    frequency_changes = _valid_frequency_changes()
    frequency_changes[4]["max_hz"] = 1000

    with pytest.raises(ValueError, match="Band 4 must be 250-625 Hz"):
        validate_frequency_changes(frequency_changes)


def test_validate_frequency_changes_rejects_invalid_gain_order():
    frequency_changes = _valid_frequency_changes()
    frequency_changes[0]["min_gain_db"] = 2.0
    frequency_changes[0]["max_gain_db"] = 1.0

    with pytest.raises(ValueError, match="Invalid gain range"):
        validate_frequency_changes(frequency_changes)
