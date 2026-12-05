# Additional notes from Kundana

These notes propose extensions to the [experimental design](experimental-design.md). They add three things: a Bayesian treatment of spatial autocorrelation, a time-series layer that shows *when* a shared input went wrong, and a way to measure how spatial context changes the behavior of an LLM analyst.

## 1. Bayesianize the spatial autocorrelation

The current spatial arm is a "regularized model that uses coordinates." I think we should make that model explicitly Bayesian so that the spatial autocorrelation is a parameter with a posterior, instead of a fixed smoothing choice.

**Base model (per location or grid cell *i*).**

- Wrong confirmations: `y_i ~ Binomial(n_i, p_i)`, where `n_i` is the number of runs at *i*. This handles the **uneven sampling** case directly. A busy area with an ordinary error rate gets more data, not a higher rate.
- `logit(p_i) = x_i·β + u_i + v_i`
  - `x_i` = documented known conditions (handles the **known condition** case).
  - `u_i` = spatially structured effect (ICAR/CAR prior).
  - `v_i` = unstructured noise.
  - Use a BYM2 parameterization so a single mixing parameter (φ) says how much of the residual variation is spatial. A posterior with φ near 0 means little spatial structure is left after known conditions.

**Joint model for A and B.** The core question is whether A and B fail *together* in space. So model A's errors and B's errors as two outcomes with a multivariate CAR (MCAR) prior on their spatial effects. The posterior on the cross-correlation between the two spatial fields, ρ_AB, is the Bayesian version of "is there a shared input?" If ρ_AB is clearly positive after known conditions are accounted for, that is a lead.

Fit in Stan / brms, or R-INLA if we need speed for the pilot.

## 2. LISA and Moran's I on top of the Bayesian model

Running LISA directly on raw error rates mixes up real clusters with small-sample noise. I suggest running it on the **posterior** instead.

**Option A: univariate Moran's I/LISA with overlaps.**

1. Global Moran's I on the posterior mean of `u_i` for A, then for B, to check whether residual spatial structure exists at all.
2. Local Moran's I (LISA) for A and for B separately, to get High-High hotspot maps.
3. Overlay the two hotspot maps (and the map for the joint false-clearance outcome). Areas where A, B and the joint outcome are all High-High are the strongest leads.
4. Do this across multiple maps/seeds so we report how often the overlap lands on the planted bad feature (the misplaced bridge) versus elsewhere.

**Option B: bivariate LISA (preferred).** Bivariate local Moran's I relates A's error at *i* to the spatially lagged B error around *i*. This directly asks "where are A's errors surrounded by B's errors?" That is closer to the shared-input hypothesis than overlaying two separate maps. Lee's L is an alternative that combines Pearson correlation and spatial association.

**Bayesianizing LISA.** Compute LISA on each posterior draw rather than once on the posterior mean. That gives, for each location, a posterior probability of being a High-High cluster. Use that probability to rank the leads shown to the analyst. It also gives us a principled uncertainty band instead of a single p-value.

**Multiple testing.** LISA tests every location, so control the false discovery rate (FDR) or use the posterior probability with a fixed threshold chosen on development maps. Freeze that threshold before the test set, as the design already requires.

## 3. Temporality: ARIMA + EGARCH

Space tells us *where* the shared input bites. Time should tell us *when* it started and how long it lasted.

**Example: a mis-entered shared input.** Suppose one missile's speed is mis-entered into a parameter that both A and B read, such as a shared track-prediction setting. Neither check is broken on its own, but from that moment both inherit the same error. In the run stream we would expect:

- a shift in the error rate (the mean), and
- a burst of **volatility**: errors become larger and more clustered in time, then decay once the input is corrected or the affected episodes end.

**Model.** Build a time series per episode or time bin of the residual error (observed errors minus what the Bayesian spatial model expects).

- **ARIMA** for the mean. It captures trend and autocorrelation in the residual error rate.
- **EGARCH(1,1)** on the ARIMA residuals for the variance:
  `log σ²_t = ω + α(|z_{t−1}| − E|z|) + γ·z_{t−1} + β·log σ²_{t−1}`
  - EGARCH models log-variance, so it needs no positivity constraints.
  - The γ term captures **asymmetry**. A bad input that causes false confirmations should raise volatility more than an equal shock in the other direction. If γ is significant in the shared-input case and not in the control cases, that is a useful signal.
- The fitted conditional variance shows the **time window** of the shock. Cross-reference that window with source records (map version, parameter version) to see which input changed then.

**Extension.** A DCC-GARCH on A's and B's error series gives a *time-varying correlation* between the two checks. That is the temporal analogue of ρ_AB: a spike in dynamic correlation during the bad-input window is direct evidence that the two "independent" checks stopped being independent.

**Series length.** GARCH-family models need long series (roughly hundreds of time points) to estimate reliably. Because the run stream is synthetic, we can simply generate runs until the series is long enough. Significance comes from the permutation shuffle below, not from asymptotic p-values.

### Permutation shuffle (null distributions)

The data are synthetic, so we can build an empirical null for every statistic by shuffling. That avoids relying on distributional assumptions and keeps the checks reproducible: fix and record the seeds.

- **Time shuffle (for ARIMA/EGARCH).** Shuffle the order of runs within each episode, or shuffle blocks of runs, and refit. Shuffling destroys volatility clustering but keeps the overall error rate. If the real EGARCH α, γ and the fitted volatility spike are not outside the shuffled distribution, there is no real time window.
- **Location shuffle (for Moran's I/LISA).** Conditional permutation: hold each location's value fixed and shuffle its neighbors' values. This is the standard LISA permutation test. For bivariate LISA, shuffle B's errors across locations while keeping A fixed. That breaks any shared spatial input and gives the null for "A's errors surrounded by B's errors."
- **Pair shuffle (for ρ_AB and DCC correlation).** Pair A's errors from one map or episode with B's errors from another. Any remaining correlation is what you get without a shared input.
- **Context shuffle (for the analyst, section 4).** Give the analyst the spatial context from the wrong map. If the analyst's behavior changes just as much with the wrong map, it is reacting to having a map at all, not to the evidence in it.

Report each real statistic as a percentile of its shuffled distribution, using several hundred to a few thousand shuffles.

## 4. Bayesian spatial context → LLM behavior → semantic entropy

The analyst is a synthetic LLM analyst, so we can run it as many times as we want and shuffle its inputs (see the context shuffle above). We should measure how the spatial evidence changes its behavior, not just whether its final answer is right.

**Setup.**

1. Give the LLM the same lead under different context conditions: (a) system diagram only, (b) plus region table, (c) plus the Bayesian LISA map / posterior cluster probabilities.
2. For each lead and condition, sample many answers to the same question, e.g., "What dependency explains these errors, and should the rule change?"
3. Cluster the answers by meaning (bidirectional entailment) and compute **semantic entropy** over the clusters (Kuhn, Gal and Farquhar, 2023; Farquhar et al., *Nature*, 2024). Low entropy = the model consistently gives the same explanation. High entropy = it is unsure or confabulating.

**Dose-response on spatial autocorrelation.** Vary the strength of the spatial signal the model sees, e.g., the generator's autocorrelation, the posterior φ or ρ_AB, or a deliberately perturbed map. Then track semantic entropy as the context changes. Questions:

- Does stronger, well-calibrated spatial evidence lower entropy *and* move the answer toward the true shared input?
- Does a misleading spatial pattern (e.g., the uneven-sampling case) lower entropy on the *wrong* answer? That would be confident error, the worst outcome for assurance.

**GARCH on the LLM's response.** Order the LLM's semantic entropy (or its posterior-weighted confidence) across a sequence of runs or maps where the spatial context changes over time. Fit a GARCH/EGARCH to that series to see whether the LLM's uncertainty shows **volatility clustering**: does a shift in spatial context set off a period where its behavior becomes unstable, and how quickly does it settle? Comparing the volatility of the LLM's series with the volatility of the underlying error series (section 3) tells us whether the LLM is tracking the real signal or amplifying noise.

**Fallback if there is no LLM analyst.** If we drop the LLM analyst, the temporal analysis still runs in two layers:

1. **ARIMA + EGARCH on the run stream** (section 3): residual error over time, to find the shock window and its asymmetry.
2. **GARCH on whatever model we are using.** Take the output series of the detection model itself, e.g., the Bayesian model's predicted joint false-clearance risk, its posterior φ or ρ_AB refit on a rolling window, or the LISA hotspot probability at the flagged location. Fit a GARCH to that series. This asks the same question as the LLM version: when the spatial evidence shifts, does the model's output become volatile, and does that volatility line up with the real shock window or show up in the shuffled nulls too?

## How this fits the existing design

- The Bayesian joint model + bivariate LISA becomes the **spatial model arm**. The region table and source-search arms stay as baselines.
- The ARIMA/EGARCH layer adds a **time window** to each lead, which should cut the number of source records the analyst has to inspect.
- The semantic entropy analysis is an **additional outcome** for the synthetic LLM analyst. Without it, we run the GARCH on the detection model's output instead. Neither replaces the discovery and rule-replay checks.
- Every spatial, temporal and analyst statistic gets a **permutation null** from the synthetic generator.
- The four generator cases still apply. We should also add a temporal case: **a shared input that is wrong only for a time window** (e.g., the mis-entered missile speed) so the temporal layer has something to find.
- Same rule as before: if the simpler baselines find the same dependency with similar effort, we report that.
