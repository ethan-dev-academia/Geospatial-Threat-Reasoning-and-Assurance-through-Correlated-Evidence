"""Fit and compare local excess joint error on synthetic paired-review logs."""

import argparse
import math
import random
import statistics as stats
from collections import Counter, defaultdict
from pathlib import Path

from experiments.models.bayesian_spatial import pair_probabilities
from experiments.review.pilot import write_csv, write_json
from experiments.evaluation.study import CASES, SIDE, baseline, cell_of, error, generate


ARMS = ("constant", "space", "time", "space_time")
GRID = tuple(i / 25 for i in range(-24, 25))


def context(row):
    return row["known_condition"], row["declared_shared"]


def stratum(row, arm, time_width):
    cell = cell_of(row) if arm in ("space", "space_time") else None
    period = row["episode"] // time_width if arm in ("time", "space_time") else None
    return context(row), cell, period


def probabilities(marginal, association):
    return pair_probabilities(marginal, marginal, association)


def posterior(counts, marginal, center, scale):
    log_weights = []
    for association in GRID:
        probs = probabilities(marginal, association)
        log_likelihood = sum(count * math.log(probs[outcome]) for outcome, count in counts.items())
        log_weights.append(log_likelihood - 0.5*((association-center)/scale)**2)
    maximum = max(log_weights)
    weights = [math.exp(value-maximum) for value in log_weights]
    total = sum(weights)
    return [weight/total for weight in weights]


def summary(weights, marginal):
    predicted = Counter()
    deltas = []
    for association, weight in zip(GRID, weights, strict=True):
        probs = probabilities(marginal, association)
        deltas.append(probs[(1, 1)]-marginal**2)
        for outcome, chance in probs.items():
            predicted[outcome] += weight*chance

    def quantile(probability):
        mass = 0.0
        for delta, weight in zip(deltas, weights, strict=True):
            mass += weight
            if mass >= probability:
                return delta
        return deltas[-1]

    return predicted, {
        "excess_joint_error": predicted[(1, 1)]-marginal**2,
        "q05": quantile(0.05), "q95": quantile(0.95),
        "probability_positive_excess": sum(weight for delta, weight in zip(deltas, weights) if delta > 0),
    }


def fit(train, test, arm, time_width):
    groups = defaultdict(Counter)
    totals = defaultdict(Counter)
    marginals = {}
    for row in train:
        key = stratum(row, arm, time_width)
        outcome = error(row, "a"), error(row, "b")
        marginals[key[0]] = baseline(row, "a")
        groups[key][outcome] += 1
        totals[key[0]][outcome] += 1

    pooled = {
        key: posterior(counts, marginals[key], center=0, scale=0.5)
        for key, counts in totals.items()
    }
    predictions, estimates = {}, []
    for row in test:
        key = stratum(row, arm, time_width)
        if key in predictions:
            continue
        group = groups[key]
        marginal = baseline(row, "a")
        weights = pooled.get(key[0]) or posterior({}, marginal, center=0, scale=0.5)
        if arm != "constant" and group:
            # The shrinkage center uses other strata only. The current cell's
            # observations enter its likelihood once.
            other = totals[key[0]] - group
            external = posterior(other, marginal, center=0, scale=0.5)
            center = sum(value*weight for value, weight in zip(GRID, external))
            weights = posterior(group, marginal, center=center, scale=0.30)
        predictions[key], estimate = summary(weights, marginal)
        estimates.append({"context": list(key[0]), "cell": key[1], "period": key[2],
                          "training_runs": group.total(), **estimate})
    losses, squared = [], []
    for row in test:
        outcome = error(row, "a"), error(row, "b")
        probs = predictions[stratum(row, arm, time_width)]
        losses.append(-math.log(probs[outcome]))
        squared.append((probs[(1, 1)]-row["joint_error"])**2)
    return {"log_loss": stats.mean(losses), "joint_brier": stats.mean(squared)}, estimates


def evaluate(seed, maps_per_case, runs_per_episode, time_width):
    metrics, example = [], {}
    for index, case in enumerate(CASES):
        for replicate in range(maps_per_case):
            map_seed = seed + 1000*index + replicate
            split_rng = random.Random(map_seed + 500000)
            start = split_rng.randrange(30, 120)
            window = (start, start + split_rng.choice((35, 60, 90)))
            rows = generate(map_seed, case, runs_per_episode=runs_per_episode, temporal_window=window)
            # Hold out complete interleaved episodes. This evaluates within-map
            # interpolation, not forecasting or transfer to an unseen map.
            train, test = [], []
            for row in rows:
                (test if row["episode"] % 3 == 0 else train).append(row)
            for arm in ARMS:
                score, estimates = fit(train, test, arm, time_width)
                metrics.append({"case": case, "seed": map_seed, "arm": arm, **score})
                if case == "temporary_shared" and replicate == 0:
                    example[arm] = estimates
                    example["planted_window"] = window
    return metrics, example


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=73100)
    parser.add_argument("--maps-per-case", type=int, default=12)
    parser.add_argument("--runs-per-episode", type=int, default=20)
    parser.add_argument("--time-width", type=int, default=40)
    args = parser.parse_args()
    if not 1 <= args.maps_per_case <= 1000 or args.runs_per_episode < 1 or args.time_width < 1:
        parser.error("Use 1–1000 maps per case and positive run counts and time width.")
    metrics, example = evaluate(args.seed, args.maps_per_case, args.runs_per_episode, args.time_width)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output/"metrics.csv", metrics)
    result = {}
    for case in CASES:
        result[case] = {
            arm: {metric: stats.mean(row[metric] for row in metrics
                                     if row["case"] == case and row["arm"] == arm)
                  for metric in ("log_loss", "joint_brier")} for arm in ARMS
        }
    write_json(args.output/"summary.json", {
        "seed": args.seed, "maps_per_case": args.maps_per_case,
        "runs_per_episode": args.runs_per_episode, "time_width": args.time_width,
        "grid_side": SIDE, "results": result,
    })
    write_json(args.output/"example-excess.json", example)
    print(f"Saved {len(metrics)} held-out scores to {args.output}.")


if __name__ == "__main__":
    main()
