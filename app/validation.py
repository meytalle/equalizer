def validate_frequency_changes(
    frequency_changes: list[dict],
) -> None:
    if not frequency_changes:
        raise ValueError(
            "frequency_changes cannot be empty"
        )

    bands = sorted(
        frequency_changes,
        key=lambda band: band["min_hz"],
    )

    if bands[0]["min_hz"] != 0:
        raise ValueError(
            "Frequency ranges must start at 0 Hz"
        )

    if bands[-1]["max_hz"] != 24000:
        raise ValueError(
            "Frequency ranges must end at 24000 Hz"
        )

    for band in bands:
        if band["min_hz"] >= band["max_hz"]:
            raise ValueError(
                f"Invalid frequency range: {band}"
            )

        if band["min_gain_db"] > band["max_gain_db"]:
            raise ValueError(
                f"Invalid gain range: {band}"
            )

    for current, following in zip(
        bands,
        bands[1:],
    ):
        if current["max_hz"] != following["min_hz"]:
            raise ValueError(
                "Frequency bands contain a gap or overlap "
                f"between {current['max_hz']} Hz and "
                f"{following['min_hz']} Hz"
            )
