"""Compare source-inspection rankings on public terrain with simulated provenance."""

import argparse
import csv
import hashlib
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path


def load_terrain(path, grid):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    if grid:
        points = [(x, y, float(value)) for y, row in enumerate(rows[1:])
                  for x, value in enumerate(row[1:])]
    else:
        points = [tuple(map(float, row[1:])) for row in rows[1:]]
    low_x, low_y = (min(p[i] for p in points) for i in (0, 1))
    scale = max(max(p[0] for p in points) - low_x, max(p[1] for p in points) - low_y)
    return [((x - low_x) / scale, (y - low_y) / scale, height) for x, y, height in points]


def cell(x, y):
    return min(3, int(x * 4)), min(3, int(y * 4))


def coarse_map(points):
    blocks = defaultdict(list)
    for x, y, elevation in points:
        blocks[cell(x, y)].append(elevation)
    return {block: statistics.mean(values) for block, values in blocks.items()}


def estimate(surface, x, y):
    block = cell(x, y)
    if block not in surface:
        block = min(surface, key=lambda p: math.dist(p, block))
    return surface[block]


def run_case(points, seed, allow_shared):
    rng = random.Random(seed)
    shuffled = list(points)
    rng.shuffle(shuffled)
    partition = len(points) // 6
    training = [shuffled[i * partition:(i + 1) * partition] for i in range(3)]
    surfaces = [coarse_map(group) for group in training]
    threshold = statistics.median(point[2] for group in training for point in group)
    records = []
    for x, y, height in shuffled[3 * partition:]:
        shared = allow_shared and rng.random() < 1 / 3
        source_a, source_b = (0, 0) if shared else (1, 2)
        label_a = estimate(surfaces[source_a], x, y) >= threshold
        label_b = estimate(surfaces[source_b], x, y) >= threshold
        truth = height >= threshold
        records.append((x, y, label_a != truth and label_b != truth, shared))
    return records


def rankings(records):
    regions = defaultdict(list)
    for i, (x, y, _, _) in enumerate(records):
        regions[int(x >= 0.5), int(y >= 0.5)].append(i)
    region_scores = {
        region: statistics.mean(records[i][2] for i in indices)
        for region, indices in regions.items()
    }
    # Leave the inspected record out of its neighborhood score.
    spatial_scores = []
    for i, (x, y, _, _) in enumerate(records):
        nearby = [error for j, (u, v, error, _) in enumerate(records)
                  if i != j and (x - u)**2 + (y - v)**2 <= 0.15**2]
        spatial_scores.append(statistics.mean(nearby) if len(nearby) >= 5 else -1)
    log = sorted(range(len(records)), key=lambda i: not records[i][2])
    region = sorted(log, key=lambda i: -region_scores[
        int(records[i][0] >= 0.5), int(records[i][1] >= 0.5)
    ])
    spatial = sorted(log, key=lambda i: -spatial_scores[i])
    return {"source_order": range(len(records)), "error_log": log,
            "region": region, "spatial": spatial}


def summarize(records):
    eligible = sum(error and shared for _, _, error, shared in records)
    outcomes = {}
    for name, ordered in rankings(records).items():
        inspections = list(ordered)[:20]
        found = [rank for rank, index in enumerate(inspections, 1)
                 if all(records[index][2:])]
        outcomes[name] = {"first_shared_joint_error": found[0] if found else None,
                          "shared_joint_errors_in_budget": len(found)}
    return {
        "test_points": len(records),
        "joint_errors": sum(error for _, _, error, _ in records),
        "shared_joint_errors": eligible,
        "review_budget": 20,
        "rankings": outcomes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topo", type=Path, required=True)
    parser.add_argument("--volcano", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = {}
    for name, path, grid in (("topo_development", args.topo, False),
                             ("maungawhau_holdout", args.volcano, True)):
        terrain = load_terrain(path, grid)
        results[name] = {
            "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "measurements": len(terrain),
            "shared": [summarize(run_case(terrain, seed, True)) for seed in range(42, 47)],
            "control": [summarize(run_case(terrain, 42, False))],
        }
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
