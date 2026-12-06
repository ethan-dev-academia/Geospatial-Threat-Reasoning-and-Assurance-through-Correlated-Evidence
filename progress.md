# Research progress

**Question.** Can spatial ML help an analyst find a dependency that a whole-system threat model missed, and can that finding support a security rule someone else can check?

## Findings so far

**The clearest result is that geography helped detect persistent faults and helped focus some searches for temporary faults.** These are different jobs. An alert says a map warrants investigation. A ranking tells someone where to look once an investigation is underway. A source record verifies what the two checks actually shared.

| Question | Result from matched cases | Implication |
|---|---|---|
| Can a spatial alert find a persistent fault? | At 20 runs per episode, the static spatial scan and time-only scan both alerted on 13 cases. Spatial alone caught **21**, and time alone caught **2**. They issued **10** and **2** alerts, respectively, across 180 control maps. | The spatial scan found more persistent faults at its calibrated operating point. The extra control alerts matter when comparing the methods. |
| Can adding location improve a temporary alert? | At 80 runs per episode, time-only and space-time both alerted on 18 cases. Time-only alone caught **13**, and space-time alone caught **6**. They issued **11** and **9** alerts, respectively, across 180 controls. | Time-only caught more temporary faults overall. The methods picked up some different cases. Combining their alerts would require calibrating the combined rule on fresh controls. |
| Can location help a reviewer find a record within budget? | On 20 temporary cases, spatial ranking found **7** that the region ranking missed. One was found by both. On 20 persistent cases, spatial found **1** that regions missed, while regions found **5** that spatial missed. | Spatial ranking helped with temporary cases in this generator. It was weaker on persistent cases. The real-terrain and LLM-assisted tests also gave no advantage over regional or log review. |

**The ranking result does not establish an end-to-end detection gain.** The ranking experiment already handed each method a map to review. Its separately calibrated alert flagged none of those maps. The newer scan experiment did raise alerts, but we have yet to evaluate a single workflow that scans, ranks, verifies a source, and replays the rule on the same unseen cases.

**What we can claim now.** Spatial evidence can help at specific stages of an investigation under the tested synthetic conditions. Source records provide the evidence for a dependency. The rule replay shows what changes after verification and how many correct cases go to review. Human review time, performance on operational data, and whether the paired Bayesian field correlation is interpretable remain open.

## What we built

- **Starting threat model.** In an offline fictional training simulator, two checks can agree because they use the same synthetic terrain map. A misplaced feature can affect both checks. Wrong confirmations can be spread across the time-ordered run log but cluster on the physical map. The analyst sees the [starting threat model](research/baseline-threat-model.md). The coordinator keeps the [scoring key](research/step-1-scoring-key.md) separate.
- **Synthetic pilot.** [pilot.py](experiments/pilot.py) generates run logs, source records, regional error tables, and fixed-radius spatial evidence cards. It includes a planted shared map, uneven sampling, a documented condition, and a documented shared map. Separate maps are used for development, calibration, and testing.
- **Blind analyst review.** [blind_review.py](experiments/blind_review.py) prepared 12 fresh trials, four per view. Reviewers can inspect up to 20 distinct source records per trial. The scorer checks the cited records, and a human judges the explanation. Trial 01 has eight saved inspections. No human verdict has been submitted.
- **Bayesian spatial model.** [bayesian_spatial.py](experiments/bayesian_spatial.py) implements [Step 3a.1](research/procedure.md#3a-spatial-and-temporal-methods). It estimates A's and B's error rates by cell, their spatial correlation, and the chance both are wrong on the same run. It saves posterior summaries and optional draws. After fixing the sampler, all reported estimates in the four-chain practice fit on 900 runs passed the exploratory split R-hat cutoff of 1.05. The largest was 1.025. Checks also covered probability consistency, reproducibility with the same seed, and invalid inputs.

## What the pilot showed

On the 12 held-out synthetic maps, the fixed-radius method and the region table both flagged all **3 planted cases** and **0 of 9 controls** using separately calibrated cutoffs. The spatial lead narrowed the search. On Test 08, the top spatial lead contained **41 relevant records out of 70**. The flagged region contained **51 out of 455**. This measures the records presented for review. The blind test will measure whether people use fewer records to verify the dependency.

Once the shared source was assumed verified, replaying the revised rule reduced wrong confirmations from **159 to 25** across the three planted maps. It sent **221 additional runs** to review, including **87 correct confirmations**. These are synthetic replay results.

## Real-terrain stress test

[terrain_pilot.py](experiments/terrain_pilot.py) uses measured civilian elevations from [MASS topo](https://stat.ethz.ch/R-manual/R-devel/library/MASS/html/topo.html) and a digitized grid of [Maungawhau](https://stat.ethz.ch/R-manual/R-devel/library/datasets/help/volcano.html). Each run builds coarse maps from disjoint subsets of points and scores above/below-median elevation labels against other measured points. Source sharing is assigned randomly by design. Joint mistakes come from the resulting labels. The Maungawhau grid has 5,307 values and its source documentation cautions against treating it as accurate survey data.

On Maungawhau, the region table and the spatial ranking both found a shared-source joint error within 20 inspections in all five repeats. The median first hit was **2 inspections** for the region table and **3** for the spatial ranking. Across five 20-record budgets, the region table found **44** such records and the spatial ranking found **30**. Reviewing the error log first found **34**, and inspecting records in original order found **2**. These are automated ranking results from repeated splits of one held-out landscape. An unrestricted join of source IDs could directly find sharing in this dataset. The result applies to limited record inspection and gives little support for preferring the spatial ranking here.

Reproduce with the public [topo CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/MASS/topo.csv) and [volcano CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/datasets/volcano.csv):

```powershell
python -m experiments.terrain_pilot --topo pilot-output/terrain-inputs/topo.csv --volcano pilot-output/terrain-inputs/volcano.csv --output pilot-output/terrain-results.json
```

## Decisions and considerations

**LLM-assisted blind pilot.** A separate 12-packet run used seed 7314. A fixed ranking chosen by the LLM put same-run joint errors first, deprioritized documented low-information cases, and excluded records with declared sharing. The region arm then used regional excess error rates and the spatial arm used evidence-card order. The LLM inspected through the same 20-record interface and recorded its verdicts before scoring. All three arms found the one planted case assigned to them on their first inspection, and none claimed a new dependency on the nine controls. The scorer verified the citations. This is a small LLM-assisted result with a scripted ranking, one planted case per arm, and no measured advantage for geometry. The human trials remain separate.

- **Use geometry to guide investigation.** Compare errors against eligible runs so a busy area does not look unusual just because it produced more mistakes. Account for documented conditions before proposing a missing relationship. Use the source records to verify what the checks shared.
- **Keep the analyst in the loop.** Kundana's evidence cards show the location, observed versus expected joint errors, and run IDs. A separate reviewer can replay the revised rule. Agreement on the same run is the primary outcome. Nearby errors and correlation between spatial effects answer different questions. [Kundana's notes](research/additional-notes-from-kundana.md)
- **Keep the comparison fair.** Use the same inspection budget and source access across views. The current blind packets use the fixed-radius model and remain unchanged. Evaluate the Bayesian version separately on fresh maps. A practice fit checks sampling behavior. Held-out results are needed to assess calibration and discovery.
- **Keep extensions scoped.** Moran's I, raw-data bivariate LISA, and time-series diagnostics have been run. Posterior LISA was withheld on the refined map because the paired chains did not converge. A wrong-map human comparison and post-quantum authentication remain optional extensions.

## Follow-up evaluation

**Steps 1–3a follow-up.** [study.py](experiments/study.py) runs the three ranking methods on the same maps, with 20 inspections per method. The generator holds the individual error probabilities fixed in the hidden-input cases. Sharing changes how often the two errors occur on the same run. It also generates a temporary dependency whose known window is episodes 80–159. The executable workflow and diagnostic assumptions are in [Step 3a](research/procedure.md#3a-spatial-and-temporal-methods).

The first batch used seed 8080 with eight maps per case. The second used seed 9121 with twelve maps per case. Each batch used separate seeds for its flag calibration.

| Case, across two seeds | Error log | Region table | Spatial ranking |
|---|---:|---:|---:|
| Persistent hidden input, found within budget | 19/20 | 19/20 | 15/20 |
| Temporary hidden input, found within budget | 0/20 | 1/20 | 8/20 |

The spatial ranking helped on some temporary cases and missed more persistent cases than the simpler arms. Ranking records and deciding whether to issue a flag were evaluated separately. The spatial flag cutoff, set to the largest score across 36 separate control maps per seed, raised no flags on the 100 test maps. Its false-alert count was zero, and so was its sensitivity in this sample. Treat the ranking results as exploratory evidence about review priorities.

For a paired check, assign unsuccessful searches a rank of 21. Across the 20 temporary cases, spatial ranking reduced the average capped rank by 5.05 versus the error log and 4.90 versus regions. Exploratory paired bootstrap ranges were 2.25–8.10 and 2.20–7.95 ranks lower, respectively (2,000 map resamples, seed 417). This score combines early hits with misses. It is not a measure of human review time. In the persistent cases, both ranges included zero.

Neither the exploratory EGARCH fit nor the rolling-detector GARCH fit supplied a reliable time window on the two tested temporary cases. Their peak variance episodes fell outside the planted window. The conditional Moran and LISA diagnostics, correlation checks, and Bayesian posteriors support model inspection. Input records are still the evidence for a shared source.

The direct joint-error Bayesian fit passed the exploratory split R-hat cutoff on the refined map (maximum 1.0274). The paired field correlation still mixed poorly after changing the sampler, with chains favoring opposite signs. The report withholds the paired posterior diagnostics and posterior LISA for that fit. The raw-data LISA and direct joint-error diagnostics remain available. The paired fit needs a model that can express locally varying same-run association before its field correlation is used as evidence.

### Can a scan detect when the dependency appears?

[scan_evaluation.py](experiments/scan_evaluation.py) compares four alert rules with identical synthetic inputs: a map-wide time scan, region-by-time scan, static spatial scan, and local space-time scan. Temporary faults begin at different times and last 35, 60, or 90 episodes. The scans use fixed windows of 20, 40, and 80 episodes. For each seed and run density, each rule calibrates its own map-level threshold on 90 separate control maps. The simulation supplies the reference error rates for documented conditions.

| Scanner | Persistent alerts, 20 runs per episode | Temporary alerts, 20 runs per episode | Control alerts, 20 runs per episode | Persistent alerts, 80 runs per episode | Temporary alerts, 80 runs per episode | Control alerts, 80 runs per episode |
|---|---:|---:|---:|---:|---:|---:|
| Time only | 15 | 7 | 2 | 55 | 31 | 11 |
| Region and time | 14 | 7 | 8 | 35 | 20 | 6 |
| Space only | 34 | 7 | 10 | 60 | 19 | 8 |
| Local space and time | 13 | 5 | 5 | 42 | 24 | 9 |

Each density used two seeds, with 60 held-out maps per positive case and 180 controls in total. With 80 runs per episode, the time-only scan both alerted and identified a window with at least 50% intersection-over-union on 19 of 60 temporary cases. The local space-time scan did so on 13 of 60. More observations improved detection, but the time-only scan still caught more temporary cases and issued two more control alerts. Static spatial scanning caught the most persistent cases. These findings describe this matched synthetic comparison with known baseline rates. They do not tell us how quickly an analyst could verify the dependency.

Reproduce with `python -m experiments.scan_evaluation --output pilot-output/scan-study --seed 43000`. Repeat with seed 58000. Add `--runs-per-episode 80` and use a fresh output directory for the density check.

### Local run through Step 3a.1

Seed 62031 generated 12 maps each for development, calibration, and testing, with 900 runs per map. The fixed-radius view and region table each flagged all three planted test cases and none of the nine controls, using separately calibrated cutoffs. Across the three planted test cases, the top spatial lead contained a median of 59 records, with a median relevant share of 48%. The highest-ranked region contained a median of 463 records, with a median relevant share of 10%. This compares candidate sets. It leaves actual verification effort open. The run created 12 fresh review packets under `pilot-output/local-step-3-1/`. The original human trial remained separate.

Step 3a.1 fit the paired A/B model and direct joint-error model on two development maps, one planted shared-source case and one uneven-sampling control. Each fit used four chains with 2,500 warmup iterations and 5,500 retained draws per chain. Maximum split R-hat was 1.026 and 1.019, respectively. The 90% intervals for A/B spatial correlation were wide, overlapped, and included zero on both maps. These two fits verify that the code ran and passed its exploratory convergence checks. They leave open whether the correlation can distinguish hidden sharing from controls. The outputs are in the run's coordinator folder.

To reproduce in a fresh directory, run from the repository root:

```powershell
$run = 'pilot-output/local-step-3-1-reproduction'
python -m experiments.blind_review setup $run --seed 62031
foreach ($map in ('development-03', 'development-01')) {
    python -m experiments.bayesian_spatial "$run/coordinator/pilot/analyst/$map/run-log.csv" --warmup 2500 --draws 5500 --output "$run/coordinator/$map-posterior.json"
}
```

### Can dependence vary by place and time?

[dependence.py](experiments/dependence.py) estimates **excess joint error** directly: the chance both checks are wrong minus what independence would predict from their individual error rates. It compares constant, spatial, temporal, and space-time association while supplying the same simulator-known marginal rates to every model. This separates excess dependence from the simpler observation that both checks individually make more mistakes in one place.

Two fresh batches of 60 maps each used held-out episodes from the same maps for scoring. The constant model had lower mean held-out log loss in every case type in both batches. On the temporary cases, the time-varying model came closest. Its mean log loss was higher by about 0.0003 per run in both batches. Halving its time bins from 40 to 20 episodes widened the gap on the second batch. The space-time estimates are useful as exploratory leads, and the predictive comparison favors pooling at the tested run density.

Review checks covered the four outcome probabilities summing to one, preservation of the specified individual error rates, and recovery of opposite association signs in a controlled two-stratum case. The earlier LLM-assisted pass was a blind review of evidence packets. These implementation and statistical checks were a separate self-review. Independent review, uncertainty about the individual error rates, and prediction on future episodes remain open.

### Does the spatial scan rely on immediate neighbors?

The original scan used a radius of one grid step. The new comparison scans radii of one, two, and three steps and calibrates a single threshold for the maximum across all three. At 20 runs per episode, using the original two sets of test maps, the multiscale static scan alerted on **36 of 60 persistent cases** and **9 of 180 controls**, versus **34 of 60** and **10 of 180** at radius one. Among its 41 alerts on planted cases, 23 selected radius two or three. The multiscale space-time scan alerted on **7 of 60 temporary cases** and **1 of 180 controls**, versus **5 of 60** and **5 of 180** at radius one. These are sensitivity checks on reused test maps. The Bayesian CAR model and LISA diagnostic still use immediate adjacency directly.

**Caveat on the radii.** On the 5×5 grid a three-step neighborhood around a central cell covers 21 of the 25 cells (84% of the map), and two steps covers 13 (52%). Scans that choose radius two or three are close to map-wide counts, not local clusters. Multiscale radii need a finer grid: on 10×10, three steps covers 25% of the map.

### Second-order smoothing, third-order covariance and a space-time transition (Kundana)

[Step 3b](research/procedure.md#3b-second-order-smoothing-third-order-covariance-and-the-space-time-transition) separates the mean (first order), spatial smoothing (second order) and the A–B covariance (third order), and finds the time window with a space-time transition model. Every Moran's I value is in [morans-i.md](research/morans-i.md). Seed 8080 and the same four maps as the Step 3a diagnostics: temporary shared (8480), hidden shared (8080), uneven sampling (8180) and known condition (8280). Each fit used 4 chains.

**Why the paired fit failed before.** The generator holds individual error rates fixed, so A's and B's separate fields contain no planted signal. ρ_AB had nothing to estimate, and the chains drifted to opposite signs. With the covariance modelled as its own field, every estimate in all 16 higher-order fits passed split R-hat 1.05 (maximum 1.031).

**The covariance field finds the persistent shared map.** On the 10×10 grid with the second-order smoother:

| Map | Spread of association field, mean [90%] | Top-10 covariance LISA cells that are planted |
|---|---:|---:|
| Hidden shared | **0.226 [0.087, 0.398]** | **9/10** (8/10 with the first-order smoother) |
| Temporary shared | 0.035 [0.002, 0.113] | 0/10 |
| Uneven sampling | 0.109 [0.012, 0.253] | 0/10 |
| Known condition | 0.047 [0.004, 0.124] | 0/10 |

On the 5×5 grid the hidden map gave 0.167 [0.041, 0.311] and 7/10. The uneven-sampling control is a weak false lead: its oversampled corner reaches a LISA high-high probability of 0.93. Its raw joint residuals are also clustered before any model (Moran's I 0.219, conditional null p = 0.003). The spread of the association field separates it from the hidden map better than the LISA probability does.

**Moran's I on smoothed fields does not show significance.** At both orders and on both grids, the posterior Moran's I of the covariance field never exceeded the value the smoother gives with no data (second order, 10×10: 0.73–0.79 against 0.85 from the prior). Moran's I measures smoothness, and the prior sets that. Significance has to come from the spread of the association field, the raw-residual Moran's I with its conditional null, and the control maps.

**The planted temporary signal is below the noise.** With 35% of band runs sharing the map, the window adds about 9.5 extra joint errors to a 4,800-run map on average across 30 seeds. The map-wide noise SD is 16.5. EGARCH on the residuals after every order, including the covariance-hotspot-weighted series, found no window (shuffle p 0.30–1.0). The covariance field found nothing on that map either.

**The transition model recovers the window when the signal is there** (10×10, 4 chains, 2,000 warmup and 3,000 draws):

| Map | Window found | Overlap with 80–159 | P(shared) inside / outside | Top-10 footprint cells planted | Max split R-hat |
|---|---|---:|---:|---:|---:|
| Temporary, `hidden_share=1.0` | **69–158** | **0.87** | **0.75 / 0.25** | **10/10** | 1.26 |
| Temporary, default 0.35 | 174–181 | 0.00 | 0.42 / 0.35 | 0/10 | 1.10 |
| Hidden shared (persistent) | 183–212 | n/a | n/a | 9/10 | 1.11 |
| Uneven sampling | 163–203 | n/a | n/a | 0/10 | 1.08 |
| Known condition | none | n/a | n/a | 0/10 | 1.01 |

On the strong map the model found both where and when. It found neither on the default map. The result is not yet a confirmed detection. Three fits still exceed R-hat 1.05 (the strong map's footprint scale at 1.26). The window-length shuffle test gives p = 0.22 against 8 episode-shuffled fits. One of those null fits produced a 98-episode window: when the fitted footprint collapses toward zero, the two states become indistinguishable and the switch path follows its prior. The uneven-sampling control also produced a 41-episode window. The persistent map should be shared in every episode, but it gave a partial window.

**Next for Step 3b.** Use a window statistic that requires a non-negligible footprint (for example, expected excess joint errors inside the window). Run more shuffles and longer chains. Repeat over several seeds with `hidden_share` between 0.35 and 1.0 to find the planted signal size at which the window becomes recoverable.

### Fresh Step 3b rerun

**Higher-order spatial fit.** Seed 9730, 10×10 grid, four chains, 1,200 warmup and 2,400 sampling iterations per chain, retaining every third draw. On the fresh persistent map, 32 of 100 cells contained at least one planted run. The ten highest-ranked raw joint-residual cells contained five planted cells. Covariance LISA put eight planted cells in the top ten under both smoothers. The first-order fit's maximum split R-hat was 1.059 and the second-order fit's was 1.031. This repeats the localization signal on the fresh map. It gives no increase in top-ten hits from second-order smoothing on this seed.

The uneven-sampling control had zero planted cells. Its highest second-order LISA probability was 0.962, above 0.754 on the planted map. The posterior mean association-field scale was also larger on the control (0.099 versus 0.061). Neither statistic separated the two maps on this seed. Treat the top-ten result as a ranking result after a map has been chosen for investigation. An alert threshold needs fresh controls across seeds and sampling densities.

**Fresh Step 3b transition fit.** Seed 9730, 10×10 grid, four chains, 400 warmup and 800 sampling iterations per chain, retaining every second draw. The default-strength case produced no window. The strong case selected episodes 82–157, with 0.95 intersection-over-union against the planted window, and estimated 51.1 excess joint errors inside it. Its matched shuffled copy still produced a 95-episode window and estimated 42.1 excess joint errors. Both fits exceeded the exploratory convergence cutoff (maximum split R-hat 1.184 and 2.437). The new statistic checks window size and error impact together. With one shuffle per strength and unresolved chain warnings, this is a workflow check rather than validated timing detection.

## Next steps

1. Evaluate the full workflow on fresh maps. Report how many cases alert, how many alerts lead to a verified dependency within 20 inspections, and how many controls prompt review. Compare with the same-budget non-spatial workflow.
2. Finish and score the human trials to measure verification effort. Keep the LLM-assisted results separate.
3. Save one decision record a second reviewer can replay. Report the tradeoff between catching wrong confirmations and sending correct ones to review.

See the [procedure](research/procedure.md) and [prior work](research/prior-work.md).
