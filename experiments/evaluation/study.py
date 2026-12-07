"""Reproducible synthetic study and Step 3a diagnostics for paired review logs."""

import argparse
import csv
import json
import math
import random
import statistics as stats
from pathlib import Path

from experiments.models.bayesian_spatial import grid_precision
from experiments.review.pilot import write_csv, write_json


SIDE = 5
BUDGET = 20
CASES = ("hidden_shared", "uneven_sampling", "known_condition", "known_shared", "temporary_shared")


def generate(seed, case, episodes=240, runs_per_episode=20, temporal_window=None, hidden_share=0.35):
    """Keep marginal error rates fixed across the hidden dependency contrast."""
    rng = random.Random(seed)
    phase = rng.uniform(-0.16, 0.16)
    slope = rng.choice((-0.65, 0.65))
    start, end = temporal_window or (episodes//3, 2*episodes//3)
    rows = []
    for episode in range(episodes):
        for _ in range(runs_per_episode):
            x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
            if case == "uneven_sampling" and rng.random() < 0.65:
                x, y = rng.uniform(-0.8, -0.3), rng.uniform(0.2, 0.7)
            patch = abs(y - slope*x - phase) < 0.20
            documented = case == "known_condition" and patch
            declared = case == "known_shared" and patch
            temporary = case == "temporary_shared" and start <= episode < end
            hidden = patch and (case == "hidden_shared" or temporary) and rng.random() < hidden_share
            marginal = 0.45 if documented else 0.24
            p_joint = 0.16 if hidden or declared else marginal**2
            draw = rng.random()
            a = draw < marginal
            b = draw < p_joint or marginal <= draw < 2*marginal - p_joint
            label = rng.randrange(2)
            rows.append({
                "run_id": len(rows) + 1, "episode": episode, "x": x, "y": y,
                "reference_label": label, "label_a": int(label ^ a), "label_b": int(label ^ b),
                "joint_error": int(a and b), "known_condition": int(documented),
                "declared_shared": int(declared), "hidden_shared": int(hidden),
            })
    return rows


def cell_of(row):
    return sum(min(SIDE - 1, int((row[axis] + 1)*SIDE/2))*weight
               for axis, weight in (("x", 1), ("y", SIDE)))


def baseline(row, outcome):
    p = 0.45 if row["known_condition"] else 0.24
    if outcome == "joint":
        return 0.16 if row["declared_shared"] else p*p
    return p


def error(row, outcome):
    if outcome == "joint":
        return row["joint_error"]
    return int(row["label_" + outcome] != row["reference_label"])


def cell_residuals(rows, outcome, rng=None, predictions=None):
    residuals, totals = [0.0]*(SIDE*SIDE), [0.0]*(SIDE*SIDE)
    for row in rows:
        cell = cell_of(row)
        p = baseline(row, outcome)
        if predictions is not None:
            p = predictions[cell][row["known_condition"], row["declared_shared"]]
        observed = error(row, outcome) if rng is None else int(rng.random() < p)
        residuals[cell] += observed - p
        totals[cell] += p*(1-p)
    if min(totals) <= 0:
        raise ValueError("Every cell needs eligible runs for this diagnostic.")
    return [value/math.sqrt(variance) for value, variance in zip(residuals, totals)]


def standardize(values):
    mean, deviation = stats.mean(values), stats.pstdev(values)
    return [(v-mean)/deviation for v in values] if deviation else [0.0]*len(values)


def moran(values, neighbors):
    z = standardize(values)
    return sum(z[i]*z[j] for i, adjacent in enumerate(neighbors) for j in adjacent)/sum(map(len, neighbors))


def lisa(a, b, neighbors):
    left, right = standardize(a), standardize(b)
    lag = [stats.mean(right[j] for j in adjacent) for adjacent in neighbors]
    return [(value*local, value > 0 and local > 0) for value, local in zip(left, lag)]


def posterior_lisa(chains, neighbors):
    hits = [0]*len(neighbors)
    total = 0
    for chain in chains:
        for draw in range(len(chain["spatial_A:0"])):
            a, b = ([chain[f"spatial_{outcome}:{i}"][draw] for i in range(len(neighbors))]
                    for outcome in ("A", "B"))
            for cell, (_, high_high) in enumerate(lisa(a, b, neighbors)):
                hits[cell] += high_high
            total += 1
    return [hit/total for hit in hits]


def posterior_checks(rows, draws, rng, withheld):
    neighbors = grid_precision(SIDE)[0]
    checks = {}
    for outcome, group, prefix in (("a", "paired", "A"), ("b", "paired", "B"),
                                    ("joint", "direct_joint", "joint")):
        if group in withheld:
            continue
        observed, replicated = [], []
        chains = draws[group]
        for _ in range(99):
            chain = rng.choice(chains)
            draw = rng.randrange(len(chain[f"{prefix}:0"]))
            # The diagnostic map has neither documented condition enabled.
            predictions = [{(0, 0): chain[f"{prefix}:{cell}"][draw]}
                           for cell in range(len(neighbors))]
            observed.append(moran(cell_residuals(rows, outcome, predictions=predictions), neighbors))
            replicated.append(moran(cell_residuals(rows, outcome, rng, predictions), neighbors))
        checks[outcome] = {"observed_mean": stats.mean(observed),
                           "replicated_mean": stats.mean(replicated),
                           "posterior_predictive_tail": stats.mean(b >= a for a, b in zip(observed, replicated))}
    return checks


def evidence_cards(rows, diagnostics, draws=None):
    groups = [[] for _ in range(SIDE*SIDE)]
    for row in rows:
        groups[cell_of(row)].append(row)
    cards = []
    for cell, group in enumerate(groups):
        expected = sum(baseline(row, "joint") for row in group)
        observed = sum(row["joint_error"] for row in group)
        card = {"cell": cell, "runs": len(group), "observed": observed, "expected": expected,
                "excess_rate": (observed-expected)/len(group),
                "lisa": diagnostics["spatial"]["lisa"][cell],
                "joint_error_run_ids": [row["run_id"] for row in group if row["joint_error"]]}
        if draws:
            card["posterior_high_high"] = diagnostics["posterior_lisa_high_high"][cell]
        cards.append(card)
    return sorted(cards, key=lambda card: -card["excess_rate"])[:3]


def tail(observed, simulated):
    return (1 + sum(value >= observed for value in simulated))/(len(simulated)+1)


def spatial_diagnostics(rows, rng, nulls):
    neighbors = grid_precision(SIDE)[0]
    diagnostics = {}
    # Simulate from the documented null while keeping the actual locations and denominators.
    for outcome in ("a", "b", "joint"):
        observed = moran(cell_residuals(rows, outcome), neighbors)
        null = [moran(cell_residuals(rows, outcome, rng), neighbors) for _ in range(nulls)]
        diagnostics[outcome] = {"moran": observed, "conditional_null_p": tail(observed, null)}
    a, b = (cell_residuals(rows, outcome) for outcome in ("a", "b"))
    local = lisa(a, b, neighbors)
    maximum = [max(value for value, _ in lisa(a, rng.sample(b, len(b)), neighbors))
               for _ in range(nulls)]
    diagnostics["lisa"] = [
        {"cell": i, "statistic": value, "high_high": flag,
         "exploratory_max_shuffle_p": tail(value, maximum)}
        for i, (value, flag) in enumerate(local)
    ]
    return diagnostics


def pair_check(rows, seed):
    a, b = (cell_residuals(rows, outcome) for outcome in ("a", "b"))
    observed = stats.correlation(a, b)
    unmatched = [
        stats.correlation(a, cell_residuals(generate(seed+20000+i, "temporary_shared"), "b"))
        for i in range(49)
    ]
    return {"same_map_residual_correlation": observed,
            "unmatched_map_tail": tail(observed, unmatched)}


def rank_reviews(rows):
    eligible = [row for row in rows if not row["declared_shared"]]
    region = lambda row: (row["x"] >= 0, row["y"] >= 0)
    groups = {
        key: [r for r in eligible if region(r) == key]
        for key in {(False, False), (False, True), (True, False), (True, True)}
    }
    region_excess = {key: stats.mean(r["joint_error"]-baseline(r, "joint") for r in group)
                     for key, group in groups.items() if group}
    neighbors = grid_precision(SIDE)[0]
    cells = [cell_of(r) for r in eligible]
    totals, excess = [0]*(SIDE*SIDE), [0.0]*(SIDE*SIDE)
    for cell, row in zip(cells, eligible):
        totals[cell] += 1
        excess[cell] += row["joint_error"]-baseline(row, "joint")
    spatial = [sum(excess[j] for j in [i, *adjacent])/max(1, sum(totals[j] for j in [i, *adjacent]))
               for i, adjacent in enumerate(neighbors)]
    log = sorted(eligible, key=lambda r: -r["joint_error"])
    rankings = {"error_log": log,
                "region": sorted(log, key=lambda r: (-r["joint_error"], -region_excess[region(r)])),
                "spatial": sorted(log, key=lambda r: (-r["joint_error"], -spatial[cell_of(r)]))}
    first_hits = {name: next((i for i, row in enumerate(ranked[:BUDGET], 1)
                             if row["joint_error"] and row["hidden_shared"]), None)
                  for name, ranked in rankings.items()}
    return first_hits, max(spatial)


def episode_series(rows):
    by_episode = {}
    for row in rows:
        observed, expected, variance = by_episode.get(row["episode"], (0, 0., 0.))
        p = baseline(row, "joint")
        by_episode[row["episode"]] = observed + row["joint_error"], expected + p, variance + p*(1-p)
    return [(observed-expected)/math.sqrt(variance) for observed, expected, variance in by_episode.values()]


def ar_residuals(series):
    mean = stats.mean(series)
    centered = [value-mean for value in series]
    denominator = sum(value**2 for value in centered[:-1])
    ar = sum(a*b for a,b in zip(centered, centered[1:]))/denominator if denominator else 0.
    return [b-ar*a for a,b in zip(centered, centered[1:])]


def volatility(series, exponential):
    """Compare a small fixed variance-model grid with a constant variance."""
    residual = ar_residuals(series)
    variance = max(stats.mean(value**2 for value in residual), 1e-8)
    best = {"loss": len(residual)*(math.log(variance)+1), "params": (0.,0.,0.),
            "peak": None, "gain": 0.0}
    constant = best["loss"]
    for beta in (0.2, 0.5, 0.8):
        for alpha in (0.05, 0.15):
            for gamma in ((-0.12, 0., 0.12) if exponential else (0.,)):
                h, loss, path = variance, 0., []
                for value in residual:
                    path.append(h)
                    loss += math.log(h)+value**2/h
                    if exponential:
                        z = value/math.sqrt(h)
                        log_h = ((1-beta)*math.log(variance)+beta*math.log(h)
                                 +alpha*(abs(z)-math.sqrt(2/math.pi))+gamma*z)
                        h = math.exp(max(-12, min(12, log_h)))
                    else:
                        h = (1-alpha-beta)*variance+alpha*value**2+beta*h
                if loss < best["loss"]:
                    best = {"loss": loss, "params": (alpha,beta,gamma),
                            "peak": 1+max(range(len(path)), key=path.__getitem__),
                            "gain": constant-loss}
    return best


def temporal_diagnostics(rows, rng, nulls):
    series = episode_series(rows)
    # Rolling score represents detector output, rather than errors in a single episode.
    smooth = lambda values: [stats.mean(values[i:i+8]) for i in range(len(values)-7)]
    rolling = smooth(series)
    mean_peak = max(range(len(rolling)), key=rolling.__getitem__)
    shock = volatility(series, True)
    stability = volatility(smooth(series), False)
    shock_null, stability_null, mean_null = [], [], []
    for _ in range(nulls):
        # These generated episodes are independent and balanced. Recompute the rolling score.
        shuffled = rng.sample(series, len(series))
        shock_null.append(volatility(shuffled, True)["gain"])
        shuffled_rolling = smooth(shuffled)
        mean_null.append(max(shuffled_rolling))
        stability_null.append(volatility(shuffled_rolling, False)["gain"])
    return {"episodes": len(series), "rolling_mean_peak_start": mean_peak,
            "rolling_mean_shuffle_p": tail(rolling[mean_peak], mean_null),
            "ar1_egarch": {**shock, "shuffle_p": tail(shock["gain"], shock_null)},
            "detector_ar1_garch": {**stability, "shuffle_p": tail(stability["gain"], stability_null)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--replicates", type=int, default=8)
    parser.add_argument("--seed", type=int, default=8080)
    parser.add_argument("--draws", type=Path, help="Optional draws for the exported diagnostic map")
    parser.add_argument("--posterior", type=Path, help="Summary from the same fit as --draws")
    args = parser.parse_args()
    if args.replicates < 1:
        parser.error("Use at least one replicate.")
    if bool(args.draws) != bool(args.posterior):
        parser.error("Pass --draws and --posterior together.")
    args.output.mkdir(parents=True, exist_ok=True)
    calibration = [
        rank_reviews(generate(args.seed+100000+100*i+j, case))[1]
        for i, case in enumerate(("uneven_sampling", "known_condition", "known_shared"))
        for j in range(12)
    ]
    cutoff = max(calibration)
    results = []
    for i, case in enumerate(CASES):
        for j in range(args.replicates):
            rows = generate(args.seed+100*i+j, case)
            hits, spatial_max = rank_reviews(rows)
            results.append({"case": case, "replicate": j, **hits,
                            "spatial_flag": int(spatial_max > cutoff)})
    write_csv(args.output/"rankings.csv", results)
    rows = generate(args.seed+400, "temporary_shared")
    write_csv(args.output/"diagnostic-map.csv", [
        {key: value for key, value in row.items() if key != "hidden_shared"} for row in rows
    ])
    write_csv(args.output/"diagnostic-sources.csv", [
        {"run_id": row["run_id"],
         "source_a": "map-C" if row["hidden_shared"] or row["declared_shared"] else "map-A",
         "source_b": "map-C" if row["hidden_shared"] or row["declared_shared"] else "map-B"}
        for row in rows
    ])
    rng = random.Random(args.seed+10000)
    diagnostics = {"seed": args.seed, "spatial_cutoff": cutoff,
                   "calibration_control_maps": len(calibration),
                   "spatial": spatial_diagnostics(rows, rng, 99),
                   "pair_check": pair_check(rows, args.seed),
                   "temporal": {case: temporal_diagnostics(generate(args.seed+100*i, case), rng, 99)
                                for i, case in enumerate(CASES) if case in ("temporary_shared", "uneven_sampling")}}
    if args.draws:
        draws = json.loads(args.draws.read_text(encoding="utf-8"))
        summary = json.loads(args.posterior.read_text(encoding="utf-8"))
        if summary["grid_side"] != SIDE or summary["cell_runs"] != [
            sum(cell_of(row) == cell for row in rows) for cell in range(SIDE*SIDE)
        ]:
            parser.error("The posterior summary does not match the diagnostic grid and counts.")
        withheld = {warning["model"] for warning in summary["flagged_diagnostics"]}
        diagnostics["withheld_posterior_models"] = sorted(withheld)
        if "paired" not in withheld:
            diagnostics["posterior_lisa_high_high"] = posterior_lisa(
                draws["paired"], grid_precision(SIDE)[0])
        diagnostics["posterior_predictive_moran"] = posterior_checks(rows, draws, rng, withheld)
    diagnostics["exploratory_evidence_cards"] = evidence_cards(
        rows, diagnostics, "posterior_lisa_high_high" in diagnostics
    )
    write_json(args.output/"diagnostics.json", diagnostics)
    print(f"Saved {len(results)} matched-map ranking comparisons and diagnostic outputs.")


if __name__ == "__main__":
    main()
