"""Generate a synthetic, offline label-review pilot using only the standard library."""

import argparse
import csv
import json
import math
import random
from collections import Counter
from pathlib import Path


CASES = ("hidden_shared", "uneven_sampling", "known_condition", "known_shared")
SPLITS = ("development", "calibration", "test")


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def simulate_map(rng, map_id, case, count):
    runs, sources = [], []
    # An oblique patch crosses the fixed east/west reporting boundary.
    offset = rng.uniform(-0.2, 0.2)
    slope = rng.choice((-1, 1)) * rng.uniform(0.25, 0.65)
    for index in range(count):
        if case == "uneven_sampling" and rng.random() < 0.7:
            x, y = rng.uniform(-0.85, -0.45), rng.uniform(0.25, 0.65)
        else:
            x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
        patch = abs(y - (slope * x + offset)) < 0.12 and abs(x) < 0.8
        known_condition = case == "known_condition" and patch
        declared_shared = case == "known_shared" and patch
        shared = declared_shared or (case == "hidden_shared" and patch)
        truth = rng.randrange(2)
        error_rate = 0.35 if known_condition else 0.10
        common_error = shared and rng.random() < 0.60
        error_a = common_error or rng.random() < error_rate
        error_b = common_error or rng.random() < error_rate
        label_a, label_b = truth ^ error_a, truth ^ error_b
        run_id = f"{map_id}-{index:05}"
        # Version identifiers are distinct from the declared service relationship.
        source_a = f"{map_id}-shared-v1" if shared else f"{map_id}-a-v1"
        source_b = f"{map_id}-shared-v1" if shared else f"{map_id}-b-v1"
        runs.append({
            "run_id": run_id,
            "sequence": index,
            "x": round(x, 5),
            "y": round(y, 5),
            "region": "west" if x < 0 else "east",
            "known_condition": int(known_condition),
            "declared_shared": int(declared_shared),
            "reference_label": truth,
            "label_a": int(label_a),
            "label_b": int(label_b),
            "joint_error": int(error_a and error_b),
            "baseline_confirmed": int(label_a == label_b and not declared_shared),
        })
        sources.append({
            "run_id": run_id,
            "source_a": source_a,
            "source_b": source_b,
        })
    return runs, sources


def context(run):
    return run["known_condition"], run["declared_shared"]


def fit_baseline(maps):
    totals, errors = Counter(), Counter()
    for runs in maps:
        for run in runs:
            key = context(run)
            totals[key] += 1
            errors[key] += run["joint_error"]
    return {key: (errors[key] + 1) / (count + 2) for key, count in totals.items()}


def describe(runs, baseline):
    observed = sum(run["joint_error"] for run in runs)
    expected = sum(baseline[context(run)] for run in runs)
    return {
        "runs": len(runs),
        "observed_joint_errors": observed,
        "expected_joint_errors": round(expected, 4),
        "observed_rate": round(observed / len(runs), 4),
        "expected_rate": round(expected / len(runs), 4),
        "excess_rate": round((observed - expected) / len(runs), 4),
    }


def spatial_windows(runs, baseline, radius, minimum_runs):
    windows = []
    for ix in range(-4, 5):
        for iy in range(-4, 5):
            x, y = ix / 5, iy / 5
            nearby = [
                run for run in runs
                if math.hypot(run["x"] - x, run["y"] - y) <= radius
            ]
            if len(nearby) < minimum_runs:
                continue
            windows.append({
                "x": x,
                "y": y,
                "radius": radius,
                **describe(nearby, baseline),
                "run_ids": [run["run_id"] for run in nearby],
            })
    return sorted(windows, key=lambda window: -window["excess_rate"])


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def run_pilot(output, seed, count, replicates):
    output.mkdir(parents=True, exist_ok=False)
    analyst_root = output / "analyst"
    coordinator_root = output / "coordinator"
    analyst_root.mkdir()
    coordinator_root.mkdir()
    rng = random.Random(seed)
    datasets = {}
    for split in SPLITS:
        cases = list(CASES) * replicates
        rng.shuffle(cases)
        datasets[split] = [
            (map_id, case, *simulate_map(rng, map_id, case, count))
            for index, case in enumerate(cases)
            for map_id in [f"{split}-{index + 1:02}"]
        ]

    baseline = fit_baseline(
        runs for _, case, runs, _ in datasets["development"] if case != "hidden_shared"
    )
    radius, minimum_runs = 0.3, max(10, count // 60)
    calibration_null_maxima = [
        max((window["excess_rate"] for window in spatial_windows(
            runs, baseline, radius, minimum_runs
        )), default=0.0)
        for _, case, runs, _ in datasets["calibration"] if case != "hidden_shared"
    ]
    # An exploratory cutoff. A small number of calibration maps cannot certify error control.
    threshold = max(0.0, *calibration_null_maxima)
    scoring_rows = []
    for split, maps in datasets.items():
        for map_id, case, runs, sources in maps:
            directory = analyst_root / map_id
            directory.mkdir()
            write_csv(directory / "run-log.csv", runs)
            write_csv(directory / "source-log.csv", sources)
            write_csv(directory / "region-table.csv", [
                {"region": region, **describe(
                    [run for run in runs if run["region"] == region], baseline
                )}
                for region in ("west", "east") if any(run["region"] == region for run in runs)
            ])
            windows = spatial_windows(runs, baseline, radius, minimum_runs)
            cards = [window for window in windows if window["excess_rate"] > threshold][:3]
            write_json(directory / "spatial-view.json", {
                "threshold": threshold,
                "windows": [
                    {key: value for key, value in window.items() if key != "run_ids"}
                    for window in windows
                ],
                "evidence_cards": cards,
            })

            baseline_wrong = revised_wrong = extra_reviews = 0
            for run, source in zip(runs, sources, strict=True):
                baseline_confirmed = bool(run["baseline_confirmed"])
                revised_confirmed = baseline_confirmed and source["source_a"] != source["source_b"]
                baseline_wrong += baseline_confirmed and run["joint_error"]
                revised_wrong += revised_confirmed and run["joint_error"]
                extra_reviews += baseline_confirmed and not revised_confirmed
            scoring_rows.append({
                "map_id": map_id,
                "split": split,
                "case": case,
                "cards": len(cards),
                "wrong_confirmations_baseline": baseline_wrong,
                "wrong_confirmations_revised": revised_wrong,
                "additional_reviews": extra_reviews,
            })
    write_csv(coordinator_root / "scoring-key.csv", scoring_rows)
    write_json(coordinator_root / "settings.json", {
        "seed": seed,
        "runs_per_map": count,
        "maps_per_case_per_split": replicates,
        "radius": radius,
        "minimum_runs": minimum_runs,
        "threshold": threshold,
        "baseline_rates": {str(key): rate for key, rate in baseline.items()},
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs-per-map", type=int, default=900)
    parser.add_argument("--replicates", type=int, default=3)
    arguments = parser.parse_args()
    if arguments.runs_per_map < 200 or arguments.replicates < 1:
        parser.error("Use at least 200 runs per map and one replicate.")
    run_pilot(arguments.output, arguments.seed, arguments.runs_per_map, arguments.replicates)
    print(f"Pilot written to {arguments.output}")


if __name__ == "__main__":
    main()
