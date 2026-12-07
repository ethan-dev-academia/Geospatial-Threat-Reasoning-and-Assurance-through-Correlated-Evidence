# Procedure: Find a missing dependency with spatial geometry

**Question.** Can the physical geometry of errors help an analyst find a dependency missing from a whole-system threat model, and can that finding support a review rule someone else can check?

**Dependency.** A dependency is a relationship where a component's result relies on another component, a shared input, or an operating condition. In this experiment, A and B both depend on the same terrain map if a change to that map can affect both checks. The dependency is *missing* if the starting threat model does not represent that shared input. Mistakes clustered in the same area give us a clue. The source records show whether the checks actually used the same map.

## 1. Freeze the starting threat model

The offline fictional simulator uses two components to check an exercise label. The controller accepts matching labels when the documented sources permit treating the checks as separate. A disagreement or a documented shared source sends the case to review. The failure of interest is a wrong label getting confirmed because the controller mistakes the checks' agreement for independent evidence.

```text
Declared source A -> Check A --+
                               +-> Confirmation controller -> Confirm or review
Declared source B -> Check B --+

Documented low-information condition -> A and B
Separate simulator reference ---------> Evaluation only
```

The low-information condition is already represented and can raise both checks' error rates. In hidden-dependency cases, the underlying shared terrain map is absent from this starting model. The coordinator records the actual relationships and keeps the generated case assignments and source keys separate from the reviewer packet. This follows the systems-theoretic focus on control and feedback, and builds on established treatment of common causes. [STPA-Sec](https://doi.org/10.1145/2555938) · [NRC common-cause analysis](https://www.nrc.gov/reading-rm/doc-collections/nuregs/staff/sr2225/index)

## 2. Generate the run log

Use fictional coordinates and a fixed seed. For each run, save its ID, episode, time, location, both check outcomes, and the simulator's separate reference outcome. Save the map versions A and B used in a source log. Use the reference to label whether both checks were wrong **on the same run**.

Run `python -m experiments.review.pilot --output pilot-output` from the repository root for the first prototype. It writes the run log, source records, region table, and spatial evidence cards for each map. The coordinator directory contains case labels and a rule replay summary. Give reviewers only the files for their assigned view, the starting model, and controlled access to the source log. The pilot uses a fixed-radius neighborhood and an exploratory threshold calibrated on held-out control maps.

The original pilot generates the first four cases. The follow-up study also generates the fifth.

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

Use the same underlying data and access to source records in all three views. The current pilot and blind packets use fixed-radius spatial estimates. Step 3a runs the Bayesian and temporal follow-up on a separate dataset. A plausible wrong map is an optional control for whether reviewers use the actual geometry.

## 3a. Spatial and temporal methods

Run the reproducible follow-up with these commands from the repository root. Use matching study settings in the first and third commands.

```powershell
python -m experiments.evaluation.study --output pilot-output/refined-study
python -m experiments.models.bayesian_spatial pilot-output/refined-study/diagnostic-map.csv --warmup 2500 --draws 5500 --output pilot-output/refined-study/posterior.json --save-draws pilot-output/refined-study/draws.json
python -m experiments.evaluation.study --output pilot-output/refined-study --draws pilot-output/refined-study/draws.json --posterior pilot-output/refined-study/posterior.json
```

1. **Bayesian A and B models.** Fit the four paired outcomes with separate A and B rates, documented conditions, correlated proper CAR effects, independent cell noise, and a within-run association term. Fit a separate binomial model for the probability of both errors on the same run. Report 90% posterior intervals, split R-hat, and flagged estimates. The spatial correlation describes the fields. The source logs establish the shared input.

   The prototype fixes the CAR neighbor coupling at 0.85, uses a fixed residual scale, and gives the field correlation a prior proportional to `1 - rho^2` on `(-0.98, 0.98)`. The paired likelihood uses one common within-run association parameter. Since our generator can change within-run association while keeping marginal rates fixed, a fitted spatial correlation can respond to model mismatch. Use the direct joint-error fit for the main outcome and treat the paired spatial correlation as a sensitivity check.

   **Local dependence comparison.** Run `python -m experiments.models.dependence --output pilot-output/local-dependence`. This directly estimates excess same-run errors: the joint error probability minus the product of the individual error probabilities. Compare a shared association within each documented context with association that varies by cell, by period, or by both. The controlled comparison supplies the same known marginal rates to every arm. Each local estimate uses an empirical-Bayes prior centered on other training strata in its context. Fit on training episodes and score the four paired outcomes on held-out interleaved episodes from the same map. This tests interpolation. Forecasting and evaluation on records with unknown marginal rates require separate tests.
2. **Global Moran's I.** Compare spatial autocorrelation in context-adjusted cell residuals with a conditional simulation null that preserves locations and run counts. After fitting, compare observed and replicated residuals across posterior draws. These diagnostics address spatial fit on the exported map.
3. **Bivariate LISA.** Compare A's cell effect with B's neighboring effects. When the paired model passes the exploratory convergence checks, report the share of paired posterior draws in which both are above average. This measures spatial overlap. Keep it separate from same-run joint error and use the direct joint model for that outcome. The script withholds posterior diagnostics for fits with unresolved chain warnings.
4. **Null comparisons.** Record seeds and use a plus-one correction in shuffled-tail summaries. The local LISA shuffle is exploratory because it breaks B's spatial structure. The cross-map pairing check uses residual-map correlation as a proxy and leaves the Bayesian correlation posterior separate. The temporal null shuffles independent simulated episode scores and recomputes the rolling detector series. The max cutoff for operational spatial flags is calibrated on separate control maps.
5. **Time of a temporary shared error.** Generate 240 independent episodes with a temporary shared-input case and an uneven-sampling control. Compare an AR(1) mean model with constant variance against a fixed candidate grid for EGARCH(1,1). Report variance fit gains, their shuffle tails, and the peak episode. Report the rolling mean peak separately. A variance peak need not identify the episode when an input changed.
6. **Detector stability.** Compare constant variance with a GARCH(1,1) grid on AR(1) residuals of the rolling detector score. Recompute the rolling score after every shuffle so the null retains the overlap introduced by the rolling window. The rolling score is a simple proxy for detector output.

## 3b. Second-order smoothing, third-order covariance and the space-time transition

The generator holds A's and B's individual error rates fixed. A hidden shared map only changes how often both are wrong on the same run. So A's and B's separate fields carry no planted signal, and ρ_AB between them cannot find it. The signal lives in the A–B covariance. Step 3b models the orders separately, on a 10×10 grid (cells 0.2 wide, about 48 runs each). On the 5×5 grid the planted band is one cell wide and gets diluted inside every cell it crosses.

```powershell
python -m experiments.models.higher_order --side 10 --output pilot-output/higher-order-10x10
python -m experiments.models.higher_order --side 5 --output pilot-output/higher-order
python -m experiments.models.transition --side 10 --output pilot-output/transition-10x10
python -m experiments.models.morans_report pilot-output/higher-order/higher-order.json pilot-output/higher-order-10x10/higher-order.json --transition pilot-output/transition-10x10/transition.json --output pilot-output/morans-i.md
```

1. **First order (mean).** A's and B's error rates given the documented conditions.
2. **Second order (smoothing).** A's and B's log-odds get BYM2-style fields: a structured part with a second-order intrinsic GMRF prior (precision L², the lattice second-order random walk that penalizes curvature) plus independent cell noise. The prior is scaled so its marginal variances have geometric mean 1. The same model with a first-order ICAR (precision L) is fitted alongside for comparison.
3. **Third order (covariance).** The same-run A–B association gets its own second-order smooth field. After fitting, each cell's joint error splits into an independence part (pA·pB) and a covariance part (p11 − pA·pB). The spread of the association field says whether the covariance varies by place at all. LISA runs on the covariance part in every posterior draw, and the share of draws in which a cell is high-high ranks the leads.
4. **Moran's I at every stage.** Report raw residuals before fitting against a conditional null, the A, B, association and covariance fields after fitting at each order, and the posterior-predictive residuals. A smoothing prior is autocorrelated by construction, so report each posterior Moran's I alongside the value the same smoother gives with no data. Use this as a diagnostic and evaluate alert performance separately on control maps. The commands above write the report to `pilot-output/morans-i.md`.
5. **Space-time transition.** The time window is found by a model, not read from a volatility peak. A two-state Markov switch z_t (normal or shared) runs over episodes. Each grid cell has a smooth positive footprint g_c (second-order prior). In the shared state, cell c's association rises by g_c. The switch is summed out with the forward algorithm while the footprint is sampled, then drawn exactly by forward-filter backward-sample. A's and B's individual rates come from the run log, shrunk toward the pooled rate, and not from the simulator. The window is the longest run of episodes with P(shared) > 0.5. It is compared with fits on episode-shuffled copies of the same map. The footprint gets the third-order LISA and Moran's I treatment.
6. **Signal check.** `generate(..., hidden_share=)` controls the share of band runs that read the shared map (default 0.35). Fitting a map with `hidden_share=1.0` separates a method that fails from a generator that plants too little signal to find.

For transition comparisons, shuffle episode order separately within each selected temporary map. Fit the observed and shuffled copies with the same chain settings. Alongside window length, compare the posterior expected number of extra same-run joint errors inside the selected window. This score weights each episode by the sampled state and each observation by the fitted difference between states. A long window with little difference between states then supplies little evidence. One shuffle per map checks the workflow and cannot give a tail probability below 0.5.

**Evidence cards.** The follow-up exports observed and expected joint errors, eligible run counts, local statistics, and record IDs. A reviewer uses those IDs to inspect the underlying sources. The follow-up ranking evaluation uses the same maps and inspection budget for all three views. The generator fixes individual error probabilities across the hidden-input contrast, and sharing affects the chance of the two errors happening together. The simulation supplies the context-specific baseline rates. The follow-up is a benchmark of automated prioritization. Human review remains a separate evaluation.



## 4. Run the analyst review

Set up fresh packets with `python -m experiments.review.blind_review setup blind-test`. Start a trial with `python -m experiments.review.blind_review review blind-test trial-01`. Open the matching reviewer packet, and use the prompt to inspect at most 20 distinct source records. Keep the coordinator folder closed until scoring. Finish with a decision and the records that support it. The script saves one response per trial.

After all trials, run `python -m experiments.review.blind_review score blind-test`. A matching source citation is a mechanical check. The coordinator reads the explanation before awarding discovery credit.

Give each reviewer the starting threat model, one view, and the same source-inspection budget. Keep the answer key hidden. Use matched maps and vary the order of the views so a reviewer never sees the same case twice. Record:

- The proposed missing dependency and the source records that support it.
- How many source records the reviewer inspected and how long it took.
- Whether the reviewer found the planted dependency, rediscovered a known one, or followed a false lead.

A reviewer earns discovery credit by identifying the omitted shared map, citing the source record showing both checks used it, and explaining which controller assumption changes. An already documented dependency earns no discovery credit. Compare verified discoveries, false leads, and records inspected across the three views.

## 5. Write and replay the rule

For a verified shared dependency, revise the simulator's review rule. **If both checks relied on the same map and their agreement is the only confirmation, send the case to human review.**

Save the original and revised rules, the two map version IDs, and one example decision for each outcome. Ask another reviewer to reproduce the action from the saved records. On held-out maps, report how many incorrect confirmations pass and how many correct confirmations go to review under each rule.

## What would count as a result?

The strongest result is that the geometric view helps a reviewer verify a missed dependency more often or with less work than the log and region table, and that the revised rule makes a reproducible difference. If a simpler view performs just as well, report that. If the method finds a cluster but the records leave its cause unresolved, report the cluster as a lead.

Keep one side-by-side comparison of the three views, one table of review results, and one decision record a reader can replay. The experiment evaluates the fictional simulator. Applying the method to AI infrastructure would require separate evidence.
