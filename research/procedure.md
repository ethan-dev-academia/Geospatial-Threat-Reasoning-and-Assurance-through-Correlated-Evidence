# Procedure: Find a missing dependency with spatial geometry

**Question.** Can the physical geometry of errors help an analyst find a dependency missing from a whole-system threat model, and can that finding support a review rule someone else can check?

**Dependency.** A dependency is a relationship where a component's result relies on another component, a shared input, or an operating condition. In this experiment, A and B both depend on the same terrain map if a change to that map can affect both checks. The dependency is *missing* if the starting threat model does not represent that shared input. Mistakes clustered in the same area give us a clue. The source records show whether the checks actually used the same map.

## 1. Freeze the starting threat model

Use the fictional, offline missile-defense training simulator. Two components, A and B, produce checks of a simulated label. The simulator treats their agreement as independent confirmation. Draw the components, their known inputs and the confirmation step. In the hidden-dependency cases, leave one shared synthetic terrain map out of this starting diagram. Save a separate answer key with the true dependencies and expected outcomes.

Use [Starting threat model v1](baseline-threat-model.md) as the analyst's starting packet. The [Step 1 scoring key](step-1-scoring-key.md) is for the experiment coordinator.

## 2. Generate the run log

Use fictional coordinates and a fixed seed. For each run, save its ID, episode, time, location, both check outcomes, and the simulator's separate reference outcome. Save the map versions A and B used in a source log. Use the reference to label whether both checks were wrong **on the same run**.

Run `python pilot.py --output pilot-output` from the repository root for the first prototype. It writes the run log, source records, region table, and spatial evidence cards for each map. The coordinator directory contains case labels and a rule replay summary. Give reviewers only the files for their assigned view, the starting model, and controlled access to the source log. The pilot uses a fixed-radius neighborhood and an exploratory threshold calibrated on held-out control maps.

The current pilot generates the first four cases. Add the fifth for the temporal extension:

| Case | What to generate |
|---|---|
| Hidden shared map | Both checks use the same map with a misplaced feature. The affected area crosses two preset regions. |
| Uneven sampling | More runs occur in one area. The probability of error stays the same. |
| Known condition | Errors cluster where a condition documented in the starting model affects both checks. |
| Known shared map | Both checks use a shared map that the starting model already records and accounts for. |
| Temporary shared error | Both checks read the same map version, which is wrong only for a window of episodes and then corrected. This gives the time-series layer something to find. |

Generate multiple maps for each case. Split by map before fitting so the final test contains unseen maps. Use development maps to choose settings and calibration maps to fix thresholds and the number of leads to show.

## 3. Prepare three views of the same runs

1. **Time-ordered log.** Show cases in the order they happened, with locations and outcomes.
2. **Region table.** Show the number and rate of same-run joint mistakes in each preset region.
3. **Physical geometry.** Plot runs at their coordinates and estimate joint error rates using nearby runs. Start with a distance-weighted estimate. Use all eligible runs in the denominator and show when an area has sparse evidence. Compare against the expected rate after accounting for documented conditions. Look for patterns that cross the preset boundaries.

Use the same underlying data and access to source records in all three views. The current pilot and blind packets use fixed-radius spatial estimates. Step 3a describes the planned Bayesian and temporal extensions. A plausible wrong map is an optional control for whether reviewers use the actual geometry.

## 3a. Spatial and temporal methods

These methods produce the spatial estimate, its uncertainty, and the time window on each evidence card. Fit them on development maps, fix thresholds on calibration maps, and freeze everything before the final test.

**1. Bayesian spatial model with posteriors for A and B.** For each location *i* with `n_i` eligible runs, model A's and B's errors separately:

- `y_A,i ~ Binomial(n_i, p_A,i)` and `y_B,i ~ Binomial(n_i, p_B,i)`
- `logit(p_k,i) = x_i·β_k + u_k,i + v_k,i` for k = A, B

`x_i` holds the documented conditions. `u_k,i` is the spatially structured effect and `v_k,i` is unstructured noise, using a BYM2 prior so one mixing parameter shows how much leftover variation is spatial. The binomial count handles uneven sampling: a busy area gets more evidence, not a higher rate. Give `u_A` and `u_B` a joint (multivariate CAR) prior. The posterior of their cross-correlation, ρ_AB, measures whether A's and B's errors rise in the same places after documented conditions are accounted for. Also fit the same model to same-run joint mistakes, which remain the main outcome. Fit in Stan, brms or R-INLA.

**2. Moran's I to check the autocorrelation.** Use the same spatial weights matrix throughout.

- *Before fitting:* global Moran's I on A's and B's errors after documented conditions. This checks whether spatial autocorrelation is present at all.
- *After fitting:* global Moran's I on the model's residuals. It should be close to zero. Remaining autocorrelation means the model has missed spatial structure and its posteriors are not reliable yet.

Get p-values by permutation (step 4 below).

**3. Bivariate LISA.** Compute bivariate local Moran's I between A's spatial effect at each location and the spatially lagged B effect around it. This asks where A's errors are surrounded by B's errors, which is closer to a shared input than two separate hotspot maps. Compute it on each posterior draw. The share of draws in which a location is High-High is its cluster probability, used to rank leads. Control the false discovery rate across locations, or use a cluster-probability threshold fixed on calibration maps.

**4. Permutation nulls.** The data are synthetic, so every statistic gets an empirical null. Record the seeds.

- *Location shuffle* for Moran's I and LISA: conditional permutation of neighbors. For bivariate LISA, shuffle B across locations while holding A fixed.
- *Pair shuffle* for ρ_AB: pair A's errors from one map with B's errors from another.
- *Time shuffle* for the time-series models: reorder runs within episodes, which removes clustering in time but keeps the error rate.

Report each statistic as a percentile of its null distribution.

**5. ARIMA–EGARCH on the run stream.** Build a time series of residual joint mistakes per episode or time bin: observed minus what the Bayesian model expects. Fit ARIMA for the mean and EGARCH(1,1) on its residuals for the variance:

`log σ²_t = ω + α(|z_t−1| − E|z|) + γ·z_t−1 + β·log σ²_t−1`

The conditional variance shows the time window of a shock, such as a map version that was wrong for some episodes. γ captures asymmetry: a bad shared input should raise volatility more than an equal shock in the other direction. The window narrows which source records the analyst checks first. Generate runs until the series is long enough to fit (roughly hundreds of points).

**6. GARCH on the detection model.** Fit a GARCH to the detection model's own output over time, such as ρ_AB refit on a rolling window or the cluster probability at a flagged location. This tests whether the detector's flags are stable. If it swings just as much on time-shuffled data, it is reacting to noise.

**Make each flag explainable.** Generate a fixed-format evidence card with the area, eligible run count, observed joint mistakes, expected count given documented conditions, spatial estimate, flag threshold, and run IDs. Add the posterior intervals for A's and B's error rates, the posterior of ρ_AB, the bivariate LISA cluster probability, the Moran's I residual check, the permutation percentile, and the EGARCH time window. Show the baseline and spatial estimates side by side. These are model comparisons. Percentages attributed to a shared cause would require separate evidence. The card gives the human analyst a place to look. The analyst identifies the shared input by inspecting source records.

## 4. Run the analyst review

Set up fresh packets with `python blind_review.py setup blind-test`. Start a trial with `python blind_review.py review blind-test trial-01`. Open the matching reviewer packet, and use the prompt to inspect at most 20 distinct source records. Keep the coordinator folder closed until scoring. Finish with a decision and the records that support it. The script saves one response per trial.

After all trials, run `python blind_review.py score blind-test`. A matching source citation is a mechanical check. The coordinator reads the explanation before awarding discovery credit.

Give each reviewer the starting threat model, one view, and the same source-inspection budget. Keep the answer key hidden. Use matched maps and vary the order of the views so a reviewer never sees the same case twice. Record:

- The proposed missing dependency and the source records that support it.
- How many source records the reviewer inspected and how long it took.
- Whether the reviewer found the planted dependency, rediscovered a known one, or followed a false lead.

A spatial cluster earns discovery credit only when the reviewer identifies the omitted shared map and verifies that both checks used it. Compare the share of hidden dependencies found and false leads across the three views.

## 5. Write and replay the rule

For a verified shared dependency, revise the simulator's review rule. **If both checks relied on the same map and their agreement is the only confirmation, send the case to human review.**

Save the original and revised rules, the two map version IDs, and one example decision for each outcome. Ask another reviewer to reproduce the action from the saved records. On held-out maps, report how many incorrect confirmations pass and how many correct confirmations go to review under each rule.

## What would count as a result?

The strongest result is that the geometric view helps a reviewer verify a missed dependency more often or with less work than the log and region table, and that the revised rule makes a reproducible difference. If a simpler view performs just as well, report that. If the method finds a cluster but the records leave its cause unresolved, report the cluster as a lead.

Keep one side-by-side comparison of the three views, one table of review results, and one decision record a reader can replay. The experiment evaluates the fictional simulator. Applying the method to AI infrastructure would require separate evidence.
