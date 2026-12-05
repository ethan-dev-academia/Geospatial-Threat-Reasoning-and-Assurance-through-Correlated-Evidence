# Research progress

**Question.** Can spatial ML help an analyst find a dependency that a whole-system threat model missed, and can that finding support a security rule someone else can check?

## What we built

- **Starting threat model.** In an offline fictional training simulator, two checks can agree because they use the same synthetic terrain map. A misplaced feature can affect both checks. Wrong confirmations can be spread across the time-ordered run log but cluster on the physical map. The analyst sees the [starting threat model](research/baseline-threat-model.md). The coordinator keeps the [scoring key](research/step-1-scoring-key.md) separate.
- **Synthetic pilot.** [pilot.py](experiments/pilot.py) generates run logs, source records, regional error tables, and fixed-radius spatial evidence cards. It includes a planted shared map, uneven sampling, a documented condition, and a documented shared map. Separate maps are used for development, calibration, and testing.
- **Blind analyst review.** [blind_review.py](experiments/blind_review.py) prepared 12 fresh trials, four per view. The views are a time-ordered log, a region table, and the spatial results. Reviewers can inspect up to 20 distinct source records per trial. The scorer checks the cited records, and a human judges the explanation. No trial responses have been recorded.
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
- **Keep extensions scoped.** Moran's I, bivariate LISA, wrong-map comparisons, and time-series methods are proposed additions. Post-quantum signatures could authenticate an evidence record if long-term verification becomes relevant. The synthetic study leaves transfer to real AI infrastructure open.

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

## Next steps

1. Run and score the blind trials. Compare verified discoveries, false leads, and records inspected by view.
2. Evaluate Bayesian leads on fresh synthetic maps, including controls. Compare them against the region table and fixed-radius method at the same review budget.
3. Save one decision record a second reviewer can replay and report the tradeoff between catching wrong confirmations and sending correct ones to review.

See the [procedure](research/procedure.md) and [prior work](research/prior-work.md).
