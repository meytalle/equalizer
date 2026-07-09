"""Diagnostic script (NOT a unit test).

Calls the real OpenAI API several times with a fixed room description and reports
how stable the model's frequency-band output is. Because it makes paid, network
calls it lives in `scripts/` rather than `tests/`.

Run:
    uv run python -m scripts.model_stability_report [repetitions]
"""

import json
import statistics
import sys

from app.configs.app_config import MODEL
from app.prompts import SYSTEM_MESSAGE
from openai import OpenAI

# A fixed input so every run is comparing apples to apples.
ROOM_DESCRIPTION = (
    "היי, חשב לי מהם השינויים בתדר של אודיו שיוצא מרמקולים בחדר, בהתאם לנתונים: "
    "נפח החדר 60 מ״ק, ריצפת קרמיקה, קיר בלוק בעובי 20 ס״מ, חלון של 6 מטר בצד, "
    "ריהוט ממוצע של 5 מקומות ישיבה בחדר, מרחק האזנה הוא 4 מטר"
)


def get_frequency_changes(room_description, temperature=None, seed=None):
    """Single model call. Returns (frequency_changes, system_fingerprint)."""
    kwargs = dict(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_MESSAGE},
            {"role": "user", "content": room_description},
        ],
        response_format={"type": "json_object"},
    )
    if temperature is not None:
        kwargs["temperature"] = temperature
    if seed is not None:
        kwargs["seed"] = seed

    completion = OpenAI().chat.completions.create(**kwargs)
    content = completion.choices[0].message.content
    data = json.loads(content)
    return data["frequency_changes"], getattr(completion, "system_fingerprint", None)


def collect_runs(room_description, repetitions, temperature=None, seed=None):
    """Call the model `repetitions` times. Returns (runs, fingerprints, error)."""
    runs = []
    fingerprints = []
    for _ in range(repetitions):
        try:
            frequency_changes, fingerprint = get_frequency_changes(
                room_description, temperature=temperature, seed=seed
            )
        except Exception as error:  # noqa: BLE001 - we want to report any failure
            return runs, fingerprints, error
        runs.append(frequency_changes)
        fingerprints.append(fingerprint)
    return runs, fingerprints, None


def analyze_runs(runs):
    """Compute how stable the band structure and gain values are across runs."""
    band_counts = [len(run) for run in runs]
    boundary_signatures = [
        tuple((band["min_hz"], band["max_hz"]) for band in run) for run in runs
    ]

    analysis = {
        "band_counts": band_counts,
        "band_count_stable": len(set(band_counts)) == 1,
        "boundaries_stable": len(set(boundary_signatures)) == 1,
        "gain_stats": [],
    }

    # Per-band gain variance is only meaningful when the band layout is identical.
    if analysis["band_count_stable"] and analysis["boundaries_stable"]:
        n_bands = band_counts[0]
        for i in range(n_bands):
            min_gains = [run[i]["min_gain_db"] for run in runs]
            max_gains = [run[i]["max_gain_db"] for run in runs]
            averages = [(lo + hi) / 2 for lo, hi in zip(min_gains, max_gains)]
            analysis["gain_stats"].append(
                {
                    "hz": (runs[0][i]["min_hz"], runs[0][i]["max_hz"]),
                    "avg_mean": statistics.mean(averages),
                    "avg_stdev": statistics.pstdev(averages),
                    "avg_spread": max(averages) - min(averages),
                }
            )
    return analysis


def print_report(label, runs, fingerprints, error):
    print("\n" + "=" * 70)
    print(f"CONFIG: {label}")
    print("=" * 70)

    if error is not None:
        print(f"  Could not complete this config: {type(error).__name__}: {error}")
        if runs:
            print(f"  (completed {len(runs)} call(s) before failing)")
        return

    if not runs:
        print("  No runs collected.")
        return

    analysis = analyze_runs(runs)

    unique_fingerprints = sorted({fp for fp in fingerprints if fp})
    print(f"  repetitions:        {len(runs)}")
    print(f"  band counts:        {analysis['band_counts']}")
    print(f"  band count stable:  {analysis['band_count_stable']}")
    print(f"  boundaries stable:  {analysis['boundaries_stable']}")
    print(f"  system_fingerprint: {unique_fingerprints or ['(none returned)']}")

    if not analysis["gain_stats"]:
        print("  Band layout changed between runs -> cannot compare gains per band.")
        print("  This itself is a strong sign of high output instability.")
        return

    max_stdev = max(stat["avg_stdev"] for stat in analysis["gain_stats"])
    max_spread = max(stat["avg_spread"] for stat in analysis["gain_stats"])
    print(f"  max gain std dev:   {max_stdev:.3f} dB")
    print(f"  max gain spread:    {max_spread:.3f} dB")
    print("  per-band average gain (mean +/- stdev, spread):")
    for stat in analysis["gain_stats"]:
        lo, hi = stat["hz"]
        print(
            f"    {lo:>6}-{hi:<6} Hz: "
            f"{stat['avg_mean']:+6.2f} dB  "
            f"+/- {stat['avg_stdev']:.2f}  "
            f"(spread {stat['avg_spread']:.2f})"
        )


def main():
    repetitions = int(sys.argv[1]) if len(sys.argv) > 1 else 5

    print(f"Model: {MODEL}")
    print(f"Repetitions per config: {repetitions}")
    print(f"Fixed room description:\n  {ROOM_DESCRIPTION}")

    # Each config isolates one possible cause of the differences.
    # Note: gpt-5.x models reject temperature != 1, so seed is the only sampling
    # lever available; we test whether a fixed seed alone improves reproducibility.
    configs = [
        ("default (no seed)", {}),
        ("seed=42 (temperature left at default)", {"seed": 42}),
        ("temperature=0 attempt (documents the API limitation)", {"temperature": 0}),
    ]

    for label, kwargs in configs:
        runs, fingerprints, error = collect_runs(
            ROOM_DESCRIPTION, repetitions, **kwargs
        )
        print_report(label, runs, fingerprints, error)

    print("\n" + "=" * 70)
    print("HOW TO READ THIS")
    print("=" * 70)
    print(
        "- If 'default' shows large std dev / spread but 'temperature=0' shows ~0,\n"
        "  the instability is caused by sampling temperature.\n"
        "- If 'temperature=0' still varies, the model ignores/auto-sets temperature\n"
        "  (common for reasoning models) and is non-deterministic by design.\n"
        "- Differing 'system_fingerprint' values mean the backend changed between\n"
        "  calls, which can also change outputs even with a fixed seed.\n"
        "- If band counts/boundaries change at all, the prompt allows too much\n"
        "  structural freedom; pin the exact bands in the system prompt to fix that."
    )


if __name__ == "__main__":
    main()
