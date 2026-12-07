"""Second-order smoothing and third-order covariance models for paired review logs.

Order 1 is the mean: A's and B's error rates given the documented conditions.
Order 2 smooths what is left. A's and B's log-odds get spatial fields with a
second-order (curvature) intrinsic GMRF prior on the grid, instead of the
first-order neighbour prior.
Order 3 is the covariance. The same-run A-B association gets its own
second-order smooth field. After fitting, each cell's joint error splits into an
independence part (pA * pB) and a covariance part (p11 - pA * pB). LISA and
Moran's I run on that covariance part, and the time-series layer runs on the
residuals left after all three orders.
"""

import argparse
import json
import math
import random
import statistics as stats
from multiprocessing import Pool
from pathlib import Path

from experiments.models.bayesian_spatial import logistic, summarize
from experiments.evaluation.study import SIDE, ar_residuals, baseline, error, generate, moran, tail, volatility

CONDITIONS = ((0, 0), (1, 0), (0, 1), (1, 1))
HYPER = ("a0", "a1", "a2", "b0", "b1", "b2", "log_sigma_a", "log_sigma_b",
         "logit_phi_a", "logit_phi_b", "atanh_rho", "assoc0", "log_sigma_assoc")
FIELDS = ("spatial_A", "spatial_B", "assoc", "covariance")


# ---------------------------------------------------------------- grid

def cell_index(row, side):
    return sum(min(side - 1, int((row[axis] + 1) * side / 2)) * weight
               for axis, weight in (("x", 1), ("y", side)))


def cell_residuals(rows, outcome, side, rng=None, predictions=None):
    """study.cell_residuals on a grid of any size."""
    residuals, totals = [0.0] * (side * side), [0.0] * (side * side)
    for row in rows:
        cell = cell_index(row, side)
        p = baseline(row, outcome)
        if predictions is not None:
            p = predictions[cell][row["known_condition"], row["declared_shared"]]
        observed = error(row, outcome) if rng is None else int(rng.random() < p)
        residuals[cell] += observed - p
        totals[cell] += p * (1 - p)
    if min(totals) <= 0:
        raise ValueError("Every cell needs eligible runs for this diagnostic.")
    return [value / math.sqrt(variance) for value, variance in zip(residuals, totals)]


# ---------------------------------------------------------------- smoothers

def rook_neighbors(side=SIDE):
    n = side * side
    return [[j for j in range(n) if abs(i // side - j // side) + abs(i % side - j % side) == 1]
            for i in range(n)]


def jacobi_eigen(matrix, sweeps=60):
    """Eigenvalues and eigenvector columns of a small symmetric matrix."""
    n = len(matrix)
    a = [row[:] for row in matrix]
    v = [[float(i == j) for j in range(n)] for i in range(n)]
    for _ in range(sweeps):
        if sum(a[i][j] ** 2 for i in range(n) for j in range(i + 1, n)) < 1e-24:
            break
        for p in range(n):
            for q in range(p + 1, n):
                if abs(a[p][q]) < 1e-14:
                    continue
                theta = (a[q][q] - a[p][p]) / (2 * a[p][q])
                t = (1 if theta >= 0 else -1) / (abs(theta) + math.sqrt(theta * theta + 1))
                c = 1 / math.sqrt(t * t + 1)
                s = t * c
                for k in range(n):
                    akp, akq = a[k][p], a[k][q]
                    a[k][p], a[k][q] = c * akp - s * akq, s * akp + c * akq
                for k in range(n):
                    apk, aqk = a[p][k], a[q][k]
                    a[p][k], a[q][k] = c * apk - s * aqk, s * apk + c * aqk
                for k in range(n):
                    vkp, vkq = v[k][p], v[k][q]
                    v[k][p], v[k][q] = c * vkp - s * vkq, s * vkp + c * vkq
    return [a[i][i] for i in range(n)], v


def smoother(order, side=SIDE):
    """Square root of the scaled generalized inverse of an order-1 or order-2 IGMRF precision.

    Order 1 uses the grid Laplacian L (first-order ICAR). Order 2 uses L @ L, whose
    interior stencil (20, -8, 2, 1) is the second-order lattice random walk: it
    penalizes curvature rather than differences between neighbours. Both are scaled
    so the geometric mean of the marginal variances is 1 (Sorbye and Rue, 2014), so
    the mixing and scale parameters mean the same thing at either order.
    Returns (basis, neighbors) where field = basis @ z, z ~ N(0, I) sums to zero.
    """
    if order not in (1, 2):
        raise ValueError("Smoothing order must be 1 or 2.")
    neighbors = rook_neighbors(side)
    n = side * side
    lap = [[float(len(neighbors[i])) if i == j else -float(j in neighbors[i]) for j in range(n)]
           for i in range(n)]
    precision = lap if order == 1 else [
        [sum(lap[i][k] * lap[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
    values, vectors = jacobi_eigen(precision)
    keep = [k for k in range(n) if values[k] > 1e-9 * max(values)]
    if len(keep) != n - 1:
        raise ValueError("Expected a single constant null space.")
    basis = [[vectors[i][k] / math.sqrt(values[k]) for k in keep] for i in range(n)]
    scale = math.exp(stats.mean(math.log(sum(x * x for x in row)) for row in basis))
    return [[x / math.sqrt(scale) for x in row] for row in basis], neighbors


def matvec(basis, z):
    return [sum(b * x for b, x in zip(row, z)) for row in basis]


# ---------------------------------------------------------------- likelihood

def tallies_from_rows(rows, side):
    """Per cell: list of (condition, [n00, n10, n01, n11]) with (A error, B error) order."""
    cells = [dict() for _ in range(side * side)]
    for row in rows:
        condition = (int(row["known_condition"]), int(row["declared_shared"]))
        a = int(row["label_a"] != row["reference_label"])
        b = int(row["label_b"] != row["reference_label"])
        cells[cell_index(row, side)].setdefault(condition, [0, 0, 0, 0])[a + 2 * b] += 1
    return [sorted(cell.items()) for cell in cells]


def joint_probabilities(a, b, dependence):
    """Same interpolation as bayesian_spatial.pair_probabilities, as an ordered list."""
    joint = a * b
    joint += dependence * ((min(a, b) - joint) if dependence >= 0 else (joint - max(0., a + b - 1)))
    return (1 - a - b + joint, a - joint, b - joint, joint)


def log_prior(h):
    total = -sum(h[k] ** 2 for k in ("a1", "a2", "b1", "b2")) / 18
    total -= ((h["a0"] + 1.2) ** 2 + (h["b0"] + 1.2) ** 2) / 18
    for key in ("log_sigma_a", "log_sigma_b", "log_sigma_assoc"):
        total += -math.exp(2 * h[key]) / 2 + h[key]          # half-normal(1) on sigma
    for key in ("logit_phi_a", "logit_phi_b"):
        total += -abs(h[key]) - 2 * math.log1p(math.exp(-abs(h[key])))  # uniform phi
    rho = math.tanh(h["atanh_rho"])
    total += 2 * math.log(max(1e-300, 1 - rho * rho))      # prior on rho proportional to 1 - rho^2
    total -= h["assoc0"] ** 2 / 2
    return total


class Model:
    def __init__(self, tallies, basis):
        self.tallies, self.basis = tallies, basis
        self.n = len(tallies)
        self.m = self.n - 1

    def split(self, x):
        m, n = self.m, self.n
        return x[:m], x[m:2 * m], x[2 * m:3 * m], x[3 * m:3 * m + n], x[3 * m + n:]

    def latent(self, x):
        za, zb, zd, ea, eb = self.split(x)
        return matvec(self.basis, za), matvec(self.basis, zb), matvec(self.basis, zd), ea, eb

    def cells(self, latent, h):
        """Per-cell A and B log-odds offsets and same-run association."""
        sa, tb, sd, ea, eb = latent
        rho = math.tanh(h["atanh_rho"])
        root = math.sqrt(max(0., 1 - rho * rho))
        sig_a, sig_b, sig_d = (math.exp(h[k]) for k in ("log_sigma_a", "log_sigma_b", "log_sigma_assoc"))
        phi_a, phi_b = logistic(h["logit_phi_a"]), logistic(h["logit_phi_b"])
        out = []
        for i in range(self.n):
            spatial_a = sig_a * math.sqrt(phi_a) * sa[i]
            spatial_b = sig_b * math.sqrt(phi_b) * (rho * sa[i] + root * tb[i])
            out.append((spatial_a + sig_a * math.sqrt(1 - phi_a) * ea[i],
                        spatial_b + sig_b * math.sqrt(1 - phi_b) * eb[i],
                        sig_d * sd[i], spatial_a, spatial_b))
        return out

    def probabilities(self, cell, condition, h):
        eta_a, eta_b, assoc = cell[:3]
        a = logistic(h["a0"] + h["a1"] * condition[0] + h["a2"] * condition[1] + eta_a)
        b = logistic(h["b0"] + h["b1"] * condition[0] + h["b2"] * condition[1] + eta_b)
        return a, b, math.tanh(h["assoc0"] + assoc)

    def loglik(self, latent, h):
        total = 0.
        for cell, tallies in zip(self.cells(latent, h), self.tallies):
            for condition, counts in tallies:
                p = joint_probabilities(*self.probabilities(cell, condition, h))
                total += sum(k * math.log(max(1e-300, q)) for k, q in zip(counts, p) if k)
        return total


# ---------------------------------------------------------------- sampler

def elliptical_slice(rng, x, current, loglik):
    """Murray, Adams and MacKay (2010) for a N(0, I) prior."""
    nu = [rng.gauss(0, 1) for _ in x]
    threshold = current + math.log(rng.random())
    angle = rng.uniform(0, 2 * math.pi)
    low, high = angle - 2 * math.pi, angle
    while True:
        c, s = math.cos(angle), math.sin(angle)
        proposal = [xi * c + ni * s for xi, ni in zip(x, nu)]
        value = loglik(proposal)
        if value > threshold:
            return proposal, value
        if angle < 0:
            low = angle
        else:
            high = angle
        angle = rng.uniform(low, high)


def run_chain(task):
    tallies, order, warmup, draws, thin, seed, side = task
    basis, _ = smoother(order, side)
    model = Model(tallies, basis)
    rng = random.Random(seed)
    x = [rng.gauss(0, 0.3) for _ in range(3 * model.m + 2 * model.n)]
    h = {key: rng.gauss(0, 0.2) for key in HYPER}
    h["a0"] += -1.2
    h["b0"] += -1.2
    h["atanh_rho"] = rng.uniform(-0.8, 0.8)
    for key in ("log_sigma_a", "log_sigma_b", "log_sigma_assoc"):
        h[key] += math.log(0.5)
    steps = {key: 0.25 for key in HYPER}
    latent = model.latent(x)
    current = model.loglik(latent, h)
    samples = {}
    for iteration in range(warmup + draws):
        for _ in range(2):
            x, current = elliptical_slice(rng, x, current, lambda z: model.loglik(model.latent(z), h))
        latent = model.latent(x)
        prior = log_prior(h)
        for key in HYPER:
            old = h[key]
            h[key] = old + rng.gauss(0, steps[key])
            proposed, new_prior = model.loglik(latent, h), log_prior(h)
            accepted = math.log(rng.random()) < proposed - current + new_prior - prior
            if accepted:
                current, prior = proposed, new_prior
            else:
                h[key] = old
            if iteration < warmup:   # adapt during warmup only, toward 44% acceptance
                steps[key] *= math.exp((accepted - 0.44) / math.sqrt(iteration + 1))
        if iteration >= warmup and (iteration - warmup) % thin == 0:
            record(samples, model, latent, h)
    return samples


def record(samples, model, latent, h):
    add = lambda key, value: samples.setdefault(key, []).append(value)
    for key, value in (("sigma_A", math.exp(h["log_sigma_a"])), ("sigma_B", math.exp(h["log_sigma_b"])),
                       ("phi_A", logistic(h["logit_phi_a"])), ("phi_B", logistic(h["logit_phi_b"])),
                       ("rho_AB", math.tanh(h["atanh_rho"])), ("assoc_mean", math.tanh(h["assoc0"])),
                       ("sigma_assoc", math.exp(h["log_sigma_assoc"]))):
        add(key, value)
    for i, cell in enumerate(model.cells(latent, h)):
        a, b, dependence = model.probabilities(cell, (0, 0), h)
        p11 = joint_probabilities(a, b, dependence)[3]
        for key, value in (("A", a), ("B", b), ("joint", p11), ("covariance", p11 - a * b),
                           ("spatial_A", cell[3]), ("spatial_B", cell[4]), ("assoc", cell[2])):
            add(f"{key}:{i}", value)
        for condition in CONDITIONS[1:]:
            add(f"joint{condition}:{i}", joint_probabilities(*model.probabilities(cell, condition, h))[3])


def fit(rows, side, warmup, draws, thin, chains, seed, pool, orders=(1, 2)):
    """Fit every smoothing order at once so all chains share the pool."""
    tallies = tallies_from_rows(rows, side)
    tasks = [(tallies, order, warmup, draws, thin, seed + 7 * order + 1000 * c, side)
             for order in orders for c in range(chains)]
    results = pool.map(run_chain, tasks)
    fits = {}
    for k, order in enumerate(orders):
        chain_set = results[k * chains:(k + 1) * chains]
        keys = [key for key in chain_set[0] if not key.startswith("joint(")]
        summary = {key: summarize([chain[key] for chain in chain_set]) for key in keys}
        flagged = {key: value["split_rhat"] for key, value in summary.items()
                   if value["split_rhat"] is None or value["split_rhat"] > 1.05}
        fits[order] = (chain_set, summary, flagged)
    return fits


# ---------------------------------------------------------------- diagnostics

def field_draws(chains, name):
    n = sum(key.startswith(f"{name}:") for key in chains[0])
    return [[chain[f"{name}:{i}"][d] for i in range(n)]
            for chain in chains for d in range(len(chain[f"{name}:0"]))]


def interval(values):
    values = sorted(values)
    return {"mean": stats.mean(values), "q05": values[int(0.05 * (len(values) - 1))],
            "q95": values[int(0.95 * (len(values) - 1))]}


def local_high_high(values, neighbors):
    mean, deviation = stats.mean(values), stats.pstdev(values)
    z = [(v - mean) / deviation if deviation else 0. for v in values]
    return [z[i] > 0 and stats.mean(z[j] for j in adjacent) > 0 for i, adjacent in enumerate(neighbors)]


def prior_moran(basis, neighbors, rng, count=2000):
    return interval([moran(matvec(basis, [rng.gauss(0, 1) for _ in basis[0]]), neighbors)
                     for _ in range(count)])


def moran_block(draws, neighbors, rng, prior):
    """Posterior Moran's I, its excess over the smoother alone, and a permutation p."""
    per_draw = [moran(field, neighbors) for field in draws]
    mean_field = [stats.mean(column) for column in zip(*draws)]
    observed = moran(mean_field, neighbors)
    shuffled = [moran(rng.sample(mean_field, len(mean_field)), neighbors) for _ in range(999)]
    return {"posterior": interval(per_draw), "posterior_mean_field": observed,
            "permutation_p": tail(observed, shuffled),
            "prior_from_smoother": prior,
            "p_posterior_above_prior_mean": sum(v > prior["mean"] for v in per_draw) / len(per_draw)}


def predictive_residual_moran(rows, chains, neighbors, rng, side, count=200):
    observed, replicated = [], []
    for _ in range(count):
        chain = rng.choice(chains)
        d = rng.randrange(len(chain["joint:0"]))
        predictions = [{(0, 0): chain[f"joint:{i}"][d],
                        **{c: chain[f"joint{c}:{i}"][d] for c in CONDITIONS[1:]}}
                       for i in range(side * side)]
        observed.append(moran(cell_residuals(rows, "joint", side, predictions=predictions), neighbors))
        replicated.append(moran(cell_residuals(rows, "joint", side, rng, predictions), neighbors))
    return {"observed": interval(observed), "replicated": interval(replicated),
            "p_observed_above_replicated": sum(o > r for o, r in zip(observed, replicated)) / count}


def raw_moran(rows, neighbors, rng, side, nulls=999):
    out = {}
    for outcome in ("a", "b", "joint"):
        value = moran(cell_residuals(rows, outcome, side), neighbors)
        null = [moran(cell_residuals(rows, outcome, side, rng), neighbors) for _ in range(nulls)]
        out[outcome] = {"moran": value, "conditional_null_p": tail(value, null)}
    return out


def planted_share(rows, side):
    hits, totals = [0] * (side * side), [0] * (side * side)
    for row in rows:
        hits[cell_index(row, side)] += row["hidden_shared"]
        totals[cell_index(row, side)] += 1
    return [h / t if t else 0. for h, t in zip(hits, totals)]


# ---------------------------------------------------------------- temporal layer

def posterior_expectation(chains, side):
    """Posterior mean p11 per (cell, condition)."""
    out = []
    for i in range(side * side):
        cell = {(0, 0): stats.mean(v for chain in chains for v in chain[f"joint:{i}"])}
        for c in CONDITIONS[1:]:
            cell[c] = stats.mean(v for chain in chains for v in chain[f"joint{c}:{i}"])
        out.append(cell)
    return out


def episode_series(rows, expected, weights, side):
    """Weighted standardized residual per episode after the fitted orders are removed."""
    by_episode = {}
    for row in rows:
        cell = cell_index(row, side)
        w = weights[cell]
        p = expected[cell][row["known_condition"], row["declared_shared"]]
        o, e, v = by_episode.get(row["episode"], (0., 0., 0.))
        by_episode[row["episode"]] = o + w * row["joint_error"], e + w * p, v + w * w * p * (1 - p)
    return [(o - e) / math.sqrt(v) if v else 0. for _, (o, e, v) in sorted(by_episode.items())]


def max_segment(series):
    """Contiguous episode window with the largest residual sum (mean-shift window)."""
    best, start, total, best_window = -math.inf, 0, 0., (0, 0)
    for i, value in enumerate(series):
        if total <= 0:
            start, total = i, 0.
        total += value
        if total > best:
            best, best_window = total, (start, i + 1)
    return best_window, best


def iou(window, truth):
    overlap = max(0, min(window[1], truth[1]) - max(window[0], truth[0]))
    return overlap / (max(window[1], truth[1]) - min(window[0], truth[0]))


def temporal_block(series, rng, truth, nulls=199):
    egarch = volatility(series, True)
    window, score = max_segment(series)
    egarch_null, segment_null = [], []
    for _ in range(nulls):
        shuffled = rng.sample(series, len(series))
        egarch_null.append(volatility(shuffled, True)["gain"])
        segment_null.append(max_segment(shuffled)[1])
    # volatility() reports the peak on the AR residual index; residual t is episode t.
    peak = egarch["peak"]
    return {"egarch_params": egarch["params"], "egarch_gain": egarch["gain"],
            "egarch_shuffle_p": tail(egarch["gain"], egarch_null),
            "egarch_peak_episode": peak,
            "egarch_peak_in_window": bool(truth and peak is not None and truth[0] <= peak < truth[1]),
            "mean_window": window, "mean_window_shuffle_p": tail(score, segment_null),
            "mean_window_iou": iou(window, truth) if truth else None,
            "ar1_residual_sd": stats.pstdev(ar_residuals(series))}


# ---------------------------------------------------------------- driver

MAPS = {  # Same seeds study.py uses for its diagnostic and temporal maps (base seed 8080).
    "temporary_shared": 400, "hidden_shared": 0, "uneven_sampling": 100, "known_condition": 200}


def analyse(name, rows, fits, rng, truth, side):
    neighbors = rook_neighbors(side)
    n = side * side
    out = {"raw_residual_moran": raw_moran(rows, neighbors, rng, side), "orders": {}}
    planted = planted_share(rows, side)
    for order, (chains, summary, flagged) in fits.items():
        basis, _ = smoother(order, side)
        prior = prior_moran(basis, neighbors, rng)
        block = {"flagged_rhat": flagged,
                 "max_split_rhat": max(v["split_rhat"] for v in summary.values() if v["split_rhat"]),
                 "hyper": {k: summary[k] for k in ("sigma_A", "sigma_B", "phi_A", "phi_B", "rho_AB",
                                                   "assoc_mean", "sigma_assoc")},
                 "moran": {f: moran_block(field_draws(chains, f), neighbors, rng, prior) for f in FIELDS},
                 "predictive_residual_moran": predictive_residual_moran(rows, chains, neighbors, rng, side)}
        cov = field_draws(chains, "covariance")
        hh = [sum(col) / len(cov) for col in zip(*[local_high_high(f, neighbors) for f in cov])]
        ranked = sorted(range(len(hh)), key=lambda i: -hh[i])
        block["covariance_lisa"] = [{"cell": i, "p_high_high": hh[i], "planted_share": planted[i]}
                                    for i in ranked]
        expected = posterior_expectation(chains, side)
        total = sum(hh) or 1.
        block["temporal"] = {
            "posterior_residual": temporal_block(
                episode_series(rows, expected, [1.] * n, side), rng, truth),
            "covariance_weighted": temporal_block(
                episode_series(rows, expected, [w / total for w in hh], side), rng, truth)}
        out["orders"][order] = block
    oracle = [{c: (0.16 if c[1] else (0.45 if c[0] else 0.24) ** 2) for c in CONDITIONS}] * n
    out["first_order_temporal"] = temporal_block(episode_series(rows, oracle, [1.] * n, side), rng, truth)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=8080)
    parser.add_argument("--side", type=int, default=10, help="Grid cells per axis (study.py uses 5)")
    parser.add_argument("--warmup", type=int, default=1500)
    parser.add_argument("--draws", type=int, default=3000)
    parser.add_argument("--thin", type=int, default=3)
    parser.add_argument("--chains", type=int, default=4)
    parser.add_argument("--maps", nargs="+", default=list(MAPS), choices=list(MAPS))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if not 3 <= args.side <= 20:
        parser.error("Use a grid side from 3 to 20.")
    results = {"seed": args.seed, "side": args.side, "warmup": args.warmup, "draws_per_chain": args.draws,
               "thin": args.thin, "chains": args.chains, "maps": {}}
    with Pool(min(8, args.chains * 2)) as pool:
        for name in args.maps:
            rows = generate(args.seed + MAPS[name], name)
            truth = (80, 160) if name == "temporary_shared" else None
            fits = fit(rows, args.side, args.warmup, args.draws, args.thin, args.chains,
                       args.seed + 50000, pool)
            results["maps"][name] = analyse(name, rows, fits, random.Random(args.seed + 90000),
                                            truth, args.side)
            (args.output / "higher-order.json").write_text(json.dumps(results, indent=2) + "\n")
            print(f"{name}: done", flush=True)
    print(f"Wrote {args.output / 'higher-order.json'}")


if __name__ == "__main__":
    main()
