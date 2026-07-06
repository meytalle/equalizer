EXPECTED_FREQUENCY_BANDS = [
    (0, 30),
    (30, 60),
    (60, 120),
    (120, 250),
    (250, 625),
    (625, 1000),
    (1000, 2500),
    (2500, 4000),
    (4000, 7000),
    (7000, 10000),
    (10000, 17000),
    (17000, 24000),
]


def validate_frequency_changes(
    frequency_changes: list[dict],
) -> None:
    if not frequency_changes:
        raise ValueError(
            "frequency_changes cannot be empty"
        )

    bands = frequency_changes

    if len(bands) != len(EXPECTED_FREQUENCY_BANDS):
        raise ValueError(
            "frequency_changes must contain exactly "
            f"{len(EXPECTED_FREQUENCY_BANDS)} bands"
        )

    for index, (band, expected_band) in enumerate(
        zip(bands, EXPECTED_FREQUENCY_BANDS)
    ):
        expected_min_hz, expected_max_hz = expected_band

        if (
            band["min_hz"] != expected_min_hz
            or band["max_hz"] != expected_max_hz
        ):
            raise ValueError(
                f"Band {index} must be "
                f"{expected_min_hz}-{expected_max_hz} Hz, "
                f"got {band['min_hz']}-{band['max_hz']} Hz"
            )

        if band["min_hz"] >= band["max_hz"]:
            raise ValueError(
                f"Invalid frequency range: {band}"
            )

        if band["min_gain_db"] > band["max_gain_db"]:
            raise ValueError(
                f"Invalid gain range: {band}"
            )
