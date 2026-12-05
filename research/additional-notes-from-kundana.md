# Additional notes from Kundana

These notes propose extensions to the [experimental design](experimental-design.md). They add three things: a Bayesian treatment of spatial autocorrelation, a time-series layer that shows *when* a shared input went wrong, and a white-box way to present each flag to the human analyst.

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
- **Wrong-map control (for the analyst, section 4).** Give the analyst the evidence cards from the wrong map. If the analyst investigates just as successfully with the wrong map, the spatial evidence is not what is helping.

Report each real statistic as a percentile of its shuffled distribution, using several hundred to a few thousand shuffles.

## 4. White-box detection for the human analyst

The priority is detecting the error and making every flag explainable. The analyst should be able to see *why* a location was flagged, not just that a model flagged it. The Bayesian model is white-box by construction: every parameter has a meaning the analyst can check against the run log and source records.

**Separate the error itself from where it happens.** Follow the three questions in [research.md](research.md):

1. **Were both checks wrong on the same run?** A joint false confirmation is scored directly against the simulator's reference. No model is needed for this part.
2. **Where does that happen more often than expected?** The Bayesian joint model and bivariate LISA (sections 1–2).
3. **What did the checks share?** The analyst verifies this from source records. The model only points to where and when to look.

**Break each flag into parts.** For every flagged location, show how the predicted risk splits:

- the part explained by **documented known conditions** (`x_i·β`),
- the **spatial** part left over after those conditions (`u_i`, with φ showing how much of the leftover is spatial),
- the **shared A–B** part (the location's contribution to ρ_AB and its bivariate LISA quadrant).

If most of the risk comes from known conditions, the starting model already explains it, which is the *known condition* case. A lead is only interesting when the shared A–B part stays high after known conditions are removed.

**Evidence card per lead.** Give the analyst one structured card per flagged location:

| Field | Example |
|---|---|
| Location and runs | Cell 14, 40 runs |
| Joint false confirmations | 11 observed vs 3.2 expected given known conditions |
| Posterior risk | 0.27 (90% interval 0.18–0.38) |
| Risk split | known conditions 20%, spatial 25%, shared A–B 55% |
| Cluster probability | High-High in 94% of posterior draws |
| Time window | Volatility spike in episodes 31–44 (EGARCH) |
| Permutation check | 99th percentile of location-shuffled and wrong-map nulls |
| Check first | Map versions and parameters both A and B used in episodes 31–44 |

The card tells the analyst where to look and how sure the model is. It does not name the shared input. The analyst still has to find and verify it in the source records, which keeps discovery credit honest.

**GARCH on the detection model.** Fit a GARCH to the output series of the detection model itself, e.g., the predicted joint false-confirmation risk at a flagged location, ρ_AB refit on a rolling window, or the High-High probability over time. This shows whether the model's output becomes volatile when the spatial evidence shifts, and whether that volatility lines up with the real shock window from section 3 or also shows up in the shuffled nulls. A detector that swings just as much on shuffled data is reacting to noise.

**Do we need language processing?** I don't think it should be part of detection. The analyst is human, and what they need is clear, checkable evidence, not generated prose. My suggestion:

- **No LLM in the detection or ranking loop.** The output would vary from run to run, which breaks the "second reviewer can replay the decision" requirement.
- **Deterministic plain-language summaries.** Fill a fixed sentence template from the card, e.g., "Cell 14: 11 joint false confirmations in 40 runs, about 3.4× what known conditions predict. 55% of the risk is shared between A and B. Elevated in episodes 31–44." The same inputs always produce the same text, so it is still white-box.
- **Keep source records structured.** The generator controls the records, so log map versions and parameters as fields rather than free text. Then the analyst needs a filter, not NLP. Text processing only becomes worth it if we move to real logs written as free text, such as the AI infrastructure analogue.

## How this fits the existing design

- The Bayesian joint model + bivariate LISA becomes the **spatial model arm**. The region table and source-search arms stay as baselines.
- The ARIMA/EGARCH layer adds a **time window** to each lead, which should cut the number of source records the analyst has to inspect.
- The evidence cards and risk split make the spatial arm **white-box** for the human analyst. The GARCH on the detection model's output checks that its flags are stable. Neither replaces the discovery and rule-replay checks.
- Every spatial and temporal statistic gets a **permutation null** from the synthetic generator.
- The four generator cases still apply. We should also add a temporal case: **a shared input that is wrong only for a time window** (e.g., the mis-entered missile speed) so the temporal layer has something to find.
- Same rule as before: if the simpler baselines find the same dependency with similar effort, we report that.
