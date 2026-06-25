"""Unit tests for the stability analysis logic.

These are deterministic and make no network calls: they feed fabricated model
runs into `analyze_runs` and assert on the computed statistics. The live,
API-calling diagnostic lives in `scripts/model_stability_report.py`.
"""

from scripts.model_stability_report import analyze_runs


def _band(min_hz, max_hz, min_gain, max_gain):
    return {
        "min_hz": min_hz,
        "max_hz": max_hz,
        "min_gain_db": min_gain,
        "max_gain_db": max_gain,
    }


def test_identical_runs_are_fully_stable():
    run = [_band(0, 100, -1.0, 1.0), _band(100, 24000, -2.0, 0.0)]
    runs = [run, run, run]

    analysis = analyze_runs(runs)

    assert analysis["band_counts"] == [2, 2, 2]
    assert analysis["band_count_stable"] is True
    assert analysis["boundaries_stable"] is True
    # Identical runs => zero variance on every band.
    assert all(stat["avg_stdev"] == 0 for stat in analysis["gain_stats"])
    assert all(stat["avg_spread"] == 0 for stat in analysis["gain_stats"])


def test_differing_band_counts_marked_unstable():
    runs = [
        [_band(0, 24000, -1.0, 1.0)],
        [_band(0, 100, -1.0, 1.0), _band(100, 24000, -2.0, 0.0)],
    ]

    analysis = analyze_runs(runs)

    assert analysis["band_counts"] == [1, 2]
    assert analysis["band_count_stable"] is False
    # Gain stats are only computed when the layout is identical across runs.
    assert analysis["gain_stats"] == []


def test_same_boundaries_different_gains_reports_spread():
    runs = [
        [_band(0, 24000, 0.0, 2.0)],   # average gain = 1.0
        [_band(0, 24000, 2.0, 4.0)],   # average gain = 3.0
    ]

    analysis = analyze_runs(runs)

    assert analysis["band_count_stable"] is True
    assert analysis["boundaries_stable"] is True
    assert len(analysis["gain_stats"]) == 1

    stat = analysis["gain_stats"][0]
    assert stat["hz"] == (0, 24000)
    assert stat["avg_mean"] == 2.0
    assert stat["avg_spread"] == 2.0
    assert stat["avg_stdev"] > 0


def test_boundary_shift_detected():
    runs = [
        [_band(0, 100, -1.0, 1.0), _band(100, 24000, -2.0, 0.0)],
        [_band(0, 200, -1.0, 1.0), _band(200, 24000, -2.0, 0.0)],
    ]

    analysis = analyze_runs(runs)

    assert analysis["band_count_stable"] is True
    assert analysis["boundaries_stable"] is False
    assert analysis["gain_stats"] == []
