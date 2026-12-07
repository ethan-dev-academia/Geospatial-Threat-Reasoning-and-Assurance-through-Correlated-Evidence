"""Compare space-time and simpler alert rules on fresh synthetic episodes."""

import argparse
import math
import random
import statistics as stats
from pathlib import Path

from experiments.review.pilot import write_csv, write_json
from experiments.evaluation.study import CASES, SIDE, baseline, cell_of, generate


EPISODES = 240
WIDTHS = (20, 40, 80)
RADII = (1, 2, 3)
MODES = ("time", "region_time", "space", "space_time", "multiscale_space", "multiscale_space_time")


def neighborhoods(radius):
    return [
        [cell for cell in range(SIDE*SIDE)
         if abs(cell % SIDE-center % SIDE) + abs(cell // SIDE-center // SIDE) <= radius]
        for center in range(SIDE*SIDE)
    ]


def search_scales(args, widths, radii):
    best = {"score": -math.inf, "radius": None}
    for radius in radii:
        candidate = search(*args, neighborhoods(radius), widths)
        if candidate["score"] > best["score"]:
            best = {**candidate, "radius": radius}
    return best


def prefix(values):
    totals = [0.0]
    for value in values:
        totals.append(totals[-1] + value)
    return totals


def search(excess, variance, counts, groups, widths):
    best = {"score": -math.inf}
    for group, cells in enumerate(groups):
        residual = prefix([sum(excess[cell][t] for cell in cells) for t in range(EPISODES)])
        variances = prefix([sum(variance[cell][t] for cell in cells) for t in range(EPISODES)])
        row_counts = prefix([sum(counts[cell][t] for cell in cells) for t in range(EPISODES)])
        for width in widths:
            for start in range(0, EPISODES-width+1, 5):
                end = start+width
                if row_counts[end]-row_counts[start] < 30:
                    continue
                score = (residual[end]-residual[start])/math.sqrt(variances[end]-variances[start])
                if score > best["score"]:
                    best = {"score": score, "start": start, "end": end, "group": group}
    return best


def scores(rows):
    size = SIDE*SIDE
    excess, variance, counts = ([[0.0]*EPISODES for _ in range(size)] for _ in range(3))
    for row in rows:
        cell, t = cell_of(row), row["episode"]
        p = baseline(row, "joint")
        excess[cell][t] += row["joint_error"]-p
        variance[cell][t] += p*(1-p)
        counts[cell][t] += 1
    regions = [[i for i in range(size) if ((i%SIDE >= SIDE//2), (i//SIDE >= SIDE//2)) == (x, y)]
               for x in (False, True) for y in (False, True)]
    args = excess, variance, counts
    return {
        "time": {**search(*args, [range(size)], WIDTHS), "radius": None},
        "region_time": {**search(*args, regions, WIDTHS), "radius": None},
        "space": search_scales(args, (EPISODES,), (1,)),
        "space_time": search_scales(args, WIDTHS, (1,)),
        "multiscale_space": search_scales(args, (EPISODES,), RADII),
        "multiscale_space_time": search_scales(args, WIDTHS, RADII),
    }


def intersection_over_union(start, end, truth_start, truth_end):
    overlap = max(0, min(end, truth_end)-max(start, truth_start))
    return overlap/(max(end, truth_end)-min(start, truth_start))


def evaluate(seed, calibration, test, runs_per_episode):
    controls = ("uneven_sampling", "known_condition", "known_shared")
    reference = {arm: [] for arm in MODES}
    for case_index, case in enumerate(controls):
        for j in range(calibration):
            observed = scores(generate(seed+10000+1000*case_index+j, case,
                                       runs_per_episode=runs_per_episode))
            for arm in MODES:
                reference[arm].append(observed[arm]["score"])
    thresholds = {
        arm: sorted(values)[math.ceil(0.95*(len(values)+1))-1]
        for arm, values in reference.items()
    }
    output = []
    for case_index, case in enumerate(CASES):
        for j in range(test):
            map_seed = seed+100000+1000*case_index+j
            rng = random.Random(map_seed+500000)
            width = rng.choice((35, 60, 90))
            start = rng.randrange(25, EPISODES-width-24)
            window = (start, start+width)
            observed = scores(generate(map_seed, case, runs_per_episode=runs_per_episode,
                                       temporal_window=window))
            for arm, best in observed.items():
                output.append({"case": case, "map_seed": map_seed, "arm": arm, **best,
                               "alert": int(best["score"] > thresholds[arm]),
                               "window_iou": intersection_over_union(best["start"], best["end"], *window)
                               if case == "temporary_shared" else ""})
    return thresholds, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=43000)
    parser.add_argument("--calibration-per-control", type=int, default=30)
    parser.add_argument("--test-per-case", type=int, default=30)
    parser.add_argument("--runs-per-episode", type=int, default=20)
    args = parser.parse_args()
    if not 7 <= args.calibration_per_control <= 1000 or not 1 <= args.test_per_case <= 1000:
        parser.error("Use 7–1000 calibration maps per control and 1–1000 test maps per case.")
    if args.runs_per_episode < 1:
        parser.error("Use at least one run per episode.")
    thresholds, rows = evaluate(args.seed, args.calibration_per_control, args.test_per_case,
                                args.runs_per_episode)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output/"scans.csv", rows)
    summary = {}
    for arm in MODES:
        summary[arm] = {}
        for case in CASES:
            group = [row for row in rows if row["arm"] == arm and row["case"] == case]
            alerts = [row for row in group if row["alert"]]
            summary[arm][case] = {
                "maps": len(group), "alerts": len(alerts),
                "temporary_window_median_iou_all": stats.median(row["window_iou"] for row in group)
                if case == "temporary_shared" else None,
                "alerts_with_window_iou_at_least_0_5": sum(row["window_iou"] >= 0.5 for row in alerts)
                if case == "temporary_shared" else None,
            }
    write_json(args.output/"summary.json", {
        "seed": args.seed, "widths": WIDTHS, "radii": RADII,
        "runs_per_episode": args.runs_per_episode,
        "calibration_per_control": args.calibration_per_control, "thresholds": thresholds,
        "results": summary,
    })
    print(f"Saved {len(rows)} scan results to {args.output}.")


if __name__ == "__main__":
    main()
