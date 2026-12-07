"""Bayesian spatial error models for synthetic, paired binary review logs."""

import argparse
import csv
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def logistic(value):
    value = max(-30, min(30, value))
    return 1 / (1 + math.exp(-value))


def grid_precision(side):
    """Proper CAR precision, scaled to unit geometric-mean marginal variance."""
    size = side * side
    neighbors = [[] for _ in range(size)]
    coupling = 0.85
    for cell in range(size):
        for other in range(size):
            if abs(cell // side - other // side) + abs(cell % side - other % side) == 1:
                neighbors[cell].append(other)
    lower = [[0.0] * size for _ in range(size)]
    for i in range(size):
        for j in range(i + 1):
            entry = len(neighbors[i]) if i == j else -coupling * (j in neighbors[i])
            value = entry - sum(lower[i][k] * lower[j][k] for k in range(j))
            lower[i][j] = math.sqrt(value) if i == j else value / lower[j][j]
    variances = []
    for j in range(size):
        column = [0.0] * size
        for i in range(j, size):
            column[i] = ((i == j) - sum(lower[i][k] * column[k] for k in range(j, i))) / lower[i][i]
        variances.append(sum(value * value for value in column))
    scale = math.exp(statistics.mean(math.log(value) for value in variances))
    return neighbors, coupling, scale


def load_counts(path, side):
    cells = [defaultdict(Counter) for _ in range(side * side)]
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            x, y = float(row["x"]), float(row["y"])
            if not (-1 <= x <= 1 and -1 <= y <= 1):
                raise ValueError("Expected synthetic coordinates in [-1, 1].")
            i, j = (min(side - 1, int((value + 1) * side / 2)) for value in (x, y))
            conditions = int(row["known_condition"]), int(row["declared_shared"])
            if any(value not in (0, 1) for value in conditions):
                raise ValueError("Documented conditions must be binary.")
            if any(row[key] not in ("0", "1") for key in ("label_a", "label_b", "reference_label")):
                raise ValueError("Labels and the reference must be binary.")
            errors = tuple(int(row[key] != row["reference_label"]) for key in ("label_a", "label_b"))
            cells[j * side + i][conditions][errors] += 1
    if not any(cells):
        raise ValueError("The run log contains no observations.")
    return cells


def pair_probabilities(a, b, dependence):
    """Interpolate from independence toward either feasible joint bound."""
    joint = a * b
    lower, upper = max(0, a + b - 1), min(a, b)
    joint += dependence * ((upper - joint) if dependence >= 0 else (joint - lower))
    return {(0, 0): 1 - a - b + joint, (1, 0): a - joint,
            (0, 1): b - joint, (1, 1): joint}


def accept(rng, delta):
    return delta >= 0 or rng.random() < math.exp(delta)


def sample_chain(cells, graph, paired, warmup, draws, seed):
    rng = random.Random(seed)
    neighbors, coupling, scale = graph
    n = len(cells)
    precision_rows = [scale * (1-coupling) * len(adjacent) for adjacent in neighbors]
    channels = 2 if paired else 1
    structured = [[0.0] * n for _ in range(channels)]
    noise = [[0.0] * n for _ in range(channels)]
    beta = [[-2.0, 0.0, 0.0] for _ in range(channels)]
    mix = [0.5] * channels
    rho, dependence = 0.0, 0.0

    def probability(k, cell, condition):
        eta = beta[k][0] + sum(b * x for b, x in zip(beta[k][1:], condition))
        eta += math.sqrt(mix[k]) * structured[k][cell]
        eta += math.sqrt(1 - mix[k]) * noise[k][cell]
        return logistic(eta)

    def likelihood(cell):
        total = 0.0
        for condition, counts in cells[cell].items():
            a = probability(0, cell, condition)
            if paired:
                b = probability(1, cell, condition)
                probabilities = pair_probabilities(a, b, math.tanh(dependence))
                total += sum(number * math.log(max(1e-15, probabilities[outcome]))
                             for outcome, number in counts.items())
            else:
                hits = counts[(1, 1)]
                total += hits * math.log(a) + (counts.total() - hits) * math.log1p(-a)
        return total

    def spatial_conditional(k, cell):
        mean = coupling * sum(structured[k][j] for j in neighbors[cell]) / len(neighbors[cell])
        residual = structured[k][cell] - mean
        if paired:
            other = structured[1 - k]
            other_residual = other[cell] - coupling * sum(other[j] for j in neighbors[cell]) / len(neighbors[cell])
            residual -= rho * other_residual
        precision = scale * len(neighbors[cell]) / (1 - rho**2)
        return residual, precision

    cached = [likelihood(i) for i in range(n)]
    samples = defaultdict(list)
    for iteration in range(warmup + draws):
        for k in range(channels):
            for cell in range(n):
                for field, spatial in ((structured[k], True), (noise[k], False)):
                    old = field[cell]
                    residual, precision = spatial_conditional(k, cell) if spatial else (old, 1)
                    before = -0.5 * precision * residual**2
                    field[cell] = rng.gauss(old, 0.45)
                    residual += field[cell] - old
                    after = -0.5 * precision * residual**2
                    proposed = likelihood(cell)
                    if accept(rng, proposed - cached[cell] + after - before):
                        cached[cell] = proposed
                    else:
                        field[cell] = old
                # Gibbs update along a direction that leaves the predictor fixed.
                # This lets the spatial effect and cell noise exchange variation.
                residual, precision = spatial_conditional(k, cell)
                a, b = math.sqrt(1 - mix[k]), math.sqrt(mix[k])
                line_precision = a**2 * precision + b**2
                line_mean = (b * noise[k][cell] - a * precision * residual) / line_precision
                shift = rng.gauss(line_mean, 1 / math.sqrt(line_precision))
                structured[k][cell] += a * shift
                noise[k][cell] -= b * shift
            for vector, index, step, sigma in (
                (beta[k], 0, 0.18, 3), (beta[k], 1, 0.22, 3), (beta[k], 2, 0.22, 3),
                (mix, k, 0.12, None),
            ):
                old = vector[index]
                new = rng.gauss(old, step)
                if sigma is None and not 0 < new < 1:
                    continue
                vector[index] = new
                updated = [likelihood(i) for i in range(n)]
                prior_delta = (old**2 - new**2) / (2 * sigma**2) if sigma else 0
                if accept(rng, sum(updated) - sum(cached) + prior_delta):
                    cached = updated
                else:
                    vector[index] = old
            # Move the intercept and all cell noise together without changing predictions.
            weight = math.sqrt(1 - mix[k])
            precision = n + weight**2 / 9
            mean = (weight * beta[k][0] / 9 - sum(noise[k])) / precision
            shift = rng.gauss(mean, 1 / math.sqrt(precision))
            beta[k][0] -= weight * shift
            for cell in range(n):
                noise[k][cell] += shift
            # Exchange the overall level of the spatial field with the intercept.
            # This is another exact conditional move with an unchanged likelihood.
            weight = math.sqrt(mix[k])
            other = structured[1-k] if paired else structured[k]
            precision = sum(precision_rows)/(1-rho**2) + weight**2/9
            linear = sum(row*(u-rho*v) for row,u,v in zip(precision_rows, structured[k], other))
            mean = (weight*beta[k][0]/9 - linear/(1-rho**2))/precision
            shift = rng.gauss(mean, 1/math.sqrt(precision))
            beta[k][0] -= weight*shift
            for cell in range(n):
                structured[k][cell] += shift
        if paired:
            candidate = rng.gauss(rho, 0.12)
            if abs(candidate) < 0.98:
                # Update rho holding the independent part of B's field fixed.
                # In those coordinates its Gaussian prior cancels in the ratio.
                a, old_b = structured
                ratio = math.sqrt((1-candidate**2)/(1-rho**2))
                structured[1] = [candidate*u + ratio*(v-rho*u) for u, v in zip(a, old_b)]
                updated = [likelihood(i) for i in range(n)]
                prior_delta = math.log1p(-candidate**2) - math.log1p(-rho**2)
                if accept(rng, sum(updated) - sum(cached) + prior_delta):
                    cached = updated
                    rho = candidate
                else:
                    structured[1] = old_b
            old = dependence
            dependence = rng.gauss(old, 0.20)
            updated = [likelihood(i) for i in range(n)]
            if accept(rng, sum(updated) - sum(cached) + (old**2 - dependence**2) / 8):
                cached = updated
            else:
                dependence = old
        if iteration >= warmup:
            if paired:
                samples["rho_AB"].append(rho)
                samples["within_run_association"].append(math.tanh(dependence))
            for k, name in enumerate(("A", "B") if paired else ("joint",)):
                samples[f"phi_{name}"].append(mix[k])
                for cell in range(n):
                    samples[f"{name}:{cell}"].append(probability(k, cell, (0, 0)))
                    samples[f"spatial_{name}:{cell}"].append(math.sqrt(mix[k]) * structured[k][cell])
    return samples


def summarize(chains):
    values = sorted(value for chain in chains for value in chain)
    halves = [half for chain in chains for half in (chain[:len(chain)//2], chain[-(len(chain)//2):])]
    n = len(halves[0])
    within = statistics.mean(statistics.variance(half) for half in halves)
    between = n * statistics.variance(statistics.mean(half) for half in halves)
    rhat = math.sqrt(((n - 1) * within + between) / (n * within)) if within else None
    return {"mean": statistics.mean(values), "q05": values[int(0.05 * (len(values) - 1))],
            "q95": values[int(0.95 * (len(values) - 1))], "split_rhat": rhat}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_log", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--save-draws", type=Path, help="Optional JSON with chain-level draws")
    parser.add_argument("--side", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=1200)
    parser.add_argument("--draws", type=int, default=1200)
    parser.add_argument("--chains", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if not 2 <= args.side <= 12 or args.draws < 4 or args.warmup < 0 or args.chains < 2:
        parser.error("Use a grid side from 2 to 12, at least two chains and four draws, and nonnegative warmup.")
    paths = [args.run_log.resolve(), args.output.resolve()]
    if args.save_draws:
        paths.append(args.save_draws.resolve())
    if len(paths) != len(set(paths)):
        parser.error("The input, summary and draws must use different paths.")
    cells = load_counts(args.run_log, args.side)
    graph = grid_precision(args.side)
    output = {"grid_side": args.side, "seed": args.seed, "warmup": args.warmup,
              "draws_per_chain": args.draws, "chains": args.chains,
              "prediction_context": {"known_condition": 0, "declared_shared": 0}}
    raw_draws = {}
    for name, paired in (("paired", True), ("direct_joint", False)):
        chains = [sample_chain(cells, graph, paired, args.warmup, args.draws,
                               args.seed + i + (0 if paired else 10000)) for i in range(args.chains)]
        output[name] = {key: summarize([chain[key] for chain in chains]) for key in chains[0]}
        if args.save_draws:
            raw_draws[name] = chains
    output["cell_runs"] = [sum(counts.total() for counts in cell.values()) for cell in cells]
    output["flagged_diagnostics"] = [
        {"model": name, "parameter": key, "split_rhat": result["split_rhat"]}
        for name in ("paired", "direct_joint") for key, result in output[name].items()
        if result["split_rhat"] is None or result["split_rhat"] > 1.05
    ]
    output["diagnostic_warning"] = bool(output["flagged_diagnostics"])
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    if args.save_draws:
        args.save_draws.write_text(json.dumps(raw_draws) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}. Diagnostic warning: {output['diagnostic_warning']}.")


if __name__ == "__main__":
    main()
