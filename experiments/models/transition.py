"""Space-time transition model: a grid footprint switched on and off over episodes.

A shared map version is either in use or not, so time gets one two-state Markov
switch z_t (normal / shared). Space gets a footprint g_c > 0 on the grid, a
second-order smooth field from higher_order.smoother. In the shared state the
same-run A-B association in cell c rises by g_c:

    dependence(c, t) = tanh(alpha0 + z_t * g_c),   g_c = exp(kappa + lambda * f_c)

The switch is summed out with the forward algorithm while the footprint and scalars
are sampled, so the footprint learns from every episode weighted by how likely it is
to be shared; the switch path is then drawn exactly by forward-filter backward-sample.
A's and B's individual error rates are not taken from the simulator. They are
estimated per cell and context from the run log and shrunk toward the pooled
rate for that context. The time window is the run of episodes where
P(z_t = shared) is high. The footprint then gets the third-order LISA and
Moran's I treatment.
"""

import argparse
import json
import math
import random
import statistics as stats
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

from experiments.models.bayesian_spatial import summarize
from experiments.models.higher_order import (cell_index, iou, joint_probabilities, local_high_high, matvec,
                           elliptical_slice, rook_neighbors, smoother)
from experiments.evaluation.study import generate, moran, tail

SHRINK = 100   # pseudo-runs pulling each cell's marginal rate toward the pooled rate


def prepare(rows, side):
    """Shrunken marginal rates per (cell, context) and per-episode outcome tallies."""
    keys, a_err, b_err, totals = {}, Counter(), Counter(), Counter()
    pooled = {}
    for row in rows:
        context = (int(row["known_condition"]), int(row["declared_shared"]))
        key = (cell_index(row, side), context)
        a = int(row["label_a"] != row["reference_label"])
        b = int(row["label_b"] != row["reference_label"])
        a_err[key] += a
        b_err[key] += b
        totals[key] += 1
        stats_ = pooled.setdefault(context, [0, 0, 0])
        stats_[0] += a
        stats_[1] += b
        stats_[2] += 1
    order = sorted(totals)
    index = {key: i for i, key in enumerate(order)}
    marginals = []
    for key in order:
        pa, pb, n = pooled[key[1]]
        marginals.append(((a_err[key] + SHRINK * pa / n) / (totals[key] + SHRINK),
                          (b_err[key] + SHRINK * pb / n) / (totals[key] + SHRINK)))
    episodes = max(int(row["episode"]) for row in rows) + 1
    tallies = [Counter() for _ in range(episodes)]
    for row in rows:
        context = (int(row["known_condition"]), int(row["declared_shared"]))
        k = index[(cell_index(row, side), context)]
        a = int(row["label_a"] != row["reference_label"])
        b = int(row["label_b"] != row["reference_label"])
        tallies[int(row["episode"])][k, a + 2 * b] += 1
    return {"keys": order, "marginals": marginals,
            "tallies": [list(t.items()) for t in tallies]}


class Transition:
    def __init__(self, data, basis):
        self.keys, self.marginals, self.tallies = data["keys"], data["marginals"], data["tallies"]
        self.basis = basis

    def footprint(self, w, h):
        return [math.exp(max(-30., min(10., h["kappa"] + math.exp(h["log_lambda"]) * f)))
                for f in matvec(self.basis, w)]

    def table(self, footprint, h):
        """log P(outcome) for each (cell, context) key in each state."""
        out = []
        for (cell, _), (a, b) in zip(self.keys, self.marginals):
            row = []
            for state in (0, 1):
                dependence = math.tanh(h["alpha0"] + state * footprint[cell])
                row.append([math.log(max(1e-300, p)) for p in joint_probabilities(a, b, dependence)])
            out.append(row)
        return out

    def emissions(self, table):
        return [[sum(n * table[k][s][o] for (k, o), n in episode) for s in (0, 1)]
                for episode in self.tallies]

    def loglik(self, table, z):
        return sum(sum(n * table[k][s][o] for (k, o), n in episode)
                   for episode, s in zip(self.tallies, z))


def logsumexp(values):
    m = max(values)
    return m + math.log(sum(math.exp(v - m) for v in values))


def forward_pass(emissions, enter, leave, start=0.1):
    """Forward filter. Returns the filtered log weights and log p(data | parameters)."""
    log_t = [[math.log(1 - enter), math.log(enter)], [math.log(leave), math.log(1 - leave)]]
    prev = [math.log(1 - start) + emissions[0][0], math.log(start) + emissions[0][1]]
    forward = [prev]
    for e in emissions[1:]:
        prev = [logsumexp([prev[r] + log_t[r][s] for r in (0, 1)]) + e[s] for s in (0, 1)]
        forward.append(prev)
    return forward, logsumexp(prev)


def ffbs(rng, emissions, enter, leave, start=0.1):
    """Forward filtering, backward sampling for a two-state Markov chain."""
    log_t = [[math.log(1 - enter), math.log(enter)], [math.log(leave), math.log(1 - leave)]]
    forward = []
    prev = [math.log(1 - start) + emissions[0][0], math.log(start) + emissions[0][1]]
    forward.append(prev)
    for e in emissions[1:]:
        cur = []
        for s in (0, 1):
            terms = [prev[r] + log_t[r][s] for r in (0, 1)]
            m = max(terms)
            cur.append(m + math.log(sum(math.exp(t - m) for t in terms)) + e[s])
        forward.append(cur)
        prev = cur
    z = [0] * len(emissions)
    for t in range(len(emissions) - 1, -1, -1):
        weights = forward[t][:] if t == len(emissions) - 1 else [
            forward[t][r] + log_t[r][z[t + 1]] for r in (0, 1)]
        m = max(weights)
        p1 = math.exp(weights[1] - m) / sum(math.exp(v - m) for v in weights)
        z[t] = int(rng.random() < p1)
    return z


def log_prior(h):
    lam = math.exp(h["log_lambda"])
    total = (-h["alpha0"] ** 2 / 2 - (h["kappa"] + 1) ** 2 / (2 * 1.5 ** 2)
             - lam * lam / 2 + h["log_lambda"])
    for key in ("logit_enter", "logit_leave"):   # Beta(1, 19) on the switch probability
        e = 1 / (1 + math.exp(-h[key]))
        total += math.log(max(1e-300, e)) + 19 * math.log(max(1e-300, 1 - e))
    return total


def switch(h):
    return tuple(min(1 - 1e-9, max(1e-9, 1 / (1 + math.exp(-h[key]))))
                 for key in ("logit_enter", "logit_leave"))


def run_chain(task):
    data, side, warmup, draws, thin, seed = task
    basis, _ = smoother(2, side)
    model = Transition(data, basis)
    rng = random.Random(seed)
    w = [rng.gauss(0, 0.3) for _ in basis[0]]
    h = {"alpha0": rng.gauss(0, 0.1), "kappa": rng.gauss(-1, 0.3), "log_lambda": rng.gauss(-0.5, 0.2),
         "logit_enter": rng.gauss(-3, 0.3), "logit_leave": rng.gauss(-3, 0.3)}
    steps = {key: 0.2 for key in h}
    samples = {}

    def marginal(v):
        """log p(data | footprint, scalars) with the switch summed out by the forward pass."""
        emissions = model.emissions(model.table(model.footprint(v, h), h))
        return forward_pass(emissions, *switch(h))[1]

    current = marginal(w)
    for iteration in range(warmup + draws):
        w, current = elliptical_slice(rng, w, current, marginal)
        prior = log_prior(h)
        for key in h:
            old = h[key]
            h[key] = old + rng.gauss(0, steps[key])
            proposed = marginal(w)
            new_prior = log_prior(h)
            accepted = math.log(rng.random()) < proposed - current + new_prior - prior
            if accepted:
                current, prior = proposed, new_prior
            else:
                h[key] = old
            if iteration < warmup:
                steps[key] *= math.exp((accepted - 0.44) / math.sqrt(iteration + 1))
        if iteration >= warmup and (iteration - warmup) % thin == 0:
            # Draw the switch path exactly from its conditional given everything else.
            enter, leave = switch(h)
            z = ffbs(rng, model.emissions(model.table(model.footprint(w, h), h)), enter, leave)
            add = lambda key, value: samples.setdefault(key, []).append(value)
            footprint = model.footprint(w, h)
            for key, value in (("alpha0", h["alpha0"]), ("kappa", h["kappa"]),
                               ("lambda", math.exp(h["log_lambda"])), ("enter", enter),
                               ("leave", leave), ("shared_episodes", sum(z))):
                add(key, value)
            add("z", z[:])
            add("footprint", footprint)
    return samples


def window_from(probabilities, threshold=0.5):
    """Longest contiguous run of episodes with P(shared) above the threshold."""
    best, start = (0, 0), None
    for t, p in enumerate(probabilities + [0.]):
        if p > threshold and start is None:
            start = t
        elif p <= threshold and start is not None:
            if t - start > best[1] - best[0]:
                best = (start, t)
            start = None
    return best


def analyse(rows, chains, side, truth, rng):
    neighbors = rook_neighbors(side)
    zs = [z for chain in chains for z in chain["z"]]
    probability = [stats.mean(col) for col in zip(*zs)]
    window = window_from(probability)
    feet = [f for chain in chains for f in chain["footprint"]]
    hh = [sum(col) / len(feet) for col in zip(*[local_high_high(f, neighbors) for f in feet])]
    basis, _ = smoother(2, side)
    prior = [moran([math.exp(v) for v in matvec(basis, [rng.gauss(0, 1) for _ in basis[0]])], neighbors)
             for _ in range(1000)]
    per_draw = [moran(f, neighbors) for f in feet]
    mean_field = [stats.mean(col) for col in zip(*feet)]
    observed = moran(mean_field, neighbors)
    shuffled = [moran(rng.sample(mean_field, len(mean_field)), neighbors) for _ in range(999)]
    planted, totals = [0] * (side * side), [0] * (side * side)
    for row in rows:
        planted[cell_index(row, side)] += row["hidden_shared"]
        totals[cell_index(row, side)] += 1
    share = [p / t if t else 0. for p, t in zip(planted, totals)]
    ranked = sorted(range(side * side), key=lambda i: -hh[i])
    top = ranked[:10]
    scalars = {key: summarize([chain[key] for chain in chains])
               for key in ("alpha0", "kappa", "lambda", "enter", "leave", "shared_episodes")}
    data = prepare(rows, side)
    exposures = []
    for episode in data["tallies"][window[0]:window[1]]:
        exposure = Counter()
        for (key, _), count in episode:
            exposure[key] += count
        exposures.append(exposure)
    expected_excess = []
    for chain in chains:
        for z, footprint, alpha in zip(chain["z"], chain["footprint"], chain["alpha0"], strict=True):
            active = Counter()
            for state, exposure in zip(z[window[0]:window[1]], exposures, strict=True):
                if state:
                    active.update(exposure)
            difference = 0.0
            for key, count in active.items():
                cell, _ = data["keys"][key]
                a, b = data["marginals"][key]
                normal = joint_probabilities(a, b, math.tanh(alpha))[3]
                shared = joint_probabilities(a, b, math.tanh(alpha + footprint[cell]))[3]
                difference += count * (shared-normal)
            expected_excess.append(difference)
    return {
        "scalars": scalars,
        "max_split_rhat": max(v["split_rhat"] or 0 for v in scalars.values()),
        "p_shared_by_episode": probability,
        "window": window, "window_length": window[1] - window[0],
        "window_expected_excess_joint_errors": stats.mean(expected_excess),
        "window_iou": iou(window, truth) if truth else None,
        "mean_p_shared_inside_truth": stats.mean(probability[truth[0]:truth[1]]) if truth else None,
        "mean_p_shared_outside_truth": stats.mean(probability[:truth[0]] + probability[truth[1]:]) if truth else None,
        "footprint_moran": {"posterior_mean": stats.mean(per_draw),
                            "posterior_q05": sorted(per_draw)[int(0.05 * (len(per_draw) - 1))],
                            "posterior_q95": sorted(per_draw)[int(0.95 * (len(per_draw) - 1))],
                            "prior_mean": stats.mean(prior),
                            "p_posterior_above_prior_mean": sum(v > stats.mean(prior) for v in per_draw) / len(per_draw),
                            "posterior_mean_field": observed, "permutation_p": tail(observed, shuffled)},
        "footprint_lisa_top10": [{"cell": i, "p_high_high": hh[i], "planted_share": share[i]} for i in top],
        "top10_planted_cells": sum(share[i] > 0 for i in top),
        "planted_cells_total": sum(s > 0 for s in share),
    }


MAPS = {  # name: (generator case, seed offset, hidden_share, true window)
    "temporary_shared": ("temporary_shared", 400, 0.35, (80, 160)),
    "temporary_shared_strong": ("temporary_shared", 400, 1.0, (80, 160)),
    "hidden_shared": ("hidden_shared", 0, 0.35, None),
    "uneven_sampling": ("uneven_sampling", 100, 0.35, None),
    "known_condition": ("known_condition", 200, 0.35, None),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=8080)
    parser.add_argument("--side", type=int, default=10)
    parser.add_argument("--warmup", type=int, default=1500)
    parser.add_argument("--draws", type=int, default=3000)
    parser.add_argument("--thin", type=int, default=3)
    parser.add_argument("--chains", type=int, default=4)
    parser.add_argument("--shuffles", type=int, default=8,
                        help="Episode-order shuffles per selected temporary map")
    parser.add_argument("--maps", nargs="+", default=list(MAPS), choices=list(MAPS))
    args = parser.parse_args()
    if args.shuffles < 0:
        parser.error("Use a nonnegative number of shuffles.")
    args.output.mkdir(parents=True, exist_ok=True)
    results = {"seed": args.seed, "side": args.side, "warmup": args.warmup,
               "draws_per_chain": args.draws, "thin": args.thin, "chains": args.chains,
               "shrink_pseudo_runs": SHRINK, "maps": {}}
    path = args.output / "transition.json"
    with Pool(8) as pool:
        jobs = {}
        for name in args.maps:
            case, offset, share, truth = MAPS[name]
            rows = generate(args.seed + offset, case, hidden_share=share)
            jobs[name] = (rows, truth)
        matched_nulls = {}
        for target in ("temporary_shared", "temporary_shared_strong"):
            if target not in jobs or not args.shuffles:
                continue
            rows = jobs[target][0]
            matched_nulls[target] = []
            for s in range(args.shuffles):
                rng = random.Random(args.seed + 70000 + s)
                order = list(range(240))
                rng.shuffle(order)
                name = f"null_{target}_{s}"
                jobs[name] = ([{**row, "episode": order[row["episode"]]} for row in rows], None)
                matched_nulls[target].append(name)
        tasks, owners = [], []
        for name, (rows, _) in jobs.items():
            data = prepare(rows, args.side)
            for c in range(args.chains):
                tasks.append((data, args.side, args.warmup, args.draws, args.thin,
                              args.seed + 60000 + 1000 * c + len(owners)))
                owners.append(name)
        done = pool.map(run_chain, tasks)
    for name, (rows, truth) in jobs.items():
        chains = [chain for chain, owner in zip(done, owners) if owner == name]
        results["maps"][name] = analyse(rows, chains, args.side, truth,
                                        random.Random(args.seed + 80000))
    for target, names in matched_nulls.items():
        observed = results["maps"][target]
        for statistic in ("window_length", "window_expected_excess_joint_errors"):
            values = [results["maps"][name][statistic] for name in names]
            observed[f"{statistic}_shuffle_p"] = tail(observed[statistic], values)
    path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
