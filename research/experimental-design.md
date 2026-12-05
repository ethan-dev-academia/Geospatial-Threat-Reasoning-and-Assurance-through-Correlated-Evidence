# Experimental design: Can spatial ML reveal a missing dependency?

## Question and hypothesis

Can spatial ML help an analyst find a dependency omitted from a credible whole-system security model? Can the analyst use it to revise a decision rule that another person can check?

**Hypothesis.** When the area affected by a shared input crosses the boundaries in the threat model, a spatially smoothed view of errors will help the analyst identify the missing dependency more often than a regional error table given the same evidence and review time. A cluster is a lead. Finding and verifying the shared input is the discovery.

## Reference system

Use an offline fictional missile-defense training simulator. Two components produce checks that the simulator counts as independent confirmation of a label. In some runs, both checks rely on the same synthetic terrain map. That map contains an incorrect feature in one area, such as a misplaced bridge. A separate record of simulator truth lets the team score confirmations. The decision studied is whether to flag the confirmation for human review within the exercise.

The starting control diagram includes the controller, two feeds, the reference decision, known shared conditions, and the review path. It omits the particular shared fallback product in the positive cases. The research team records the full dependency graph before data generation and gives the analyst only the starting diagram and the evidence allowed for review.

## Build the run stream

Each run records time, fictional location, episode ID, the two check outcomes, and the simulator's reference outcome. Generate the terrain map and reference locally using fictional geography. Keep the map version used by each component in a source record that the analyst can inspect during review. The detector receives outcomes, coordinates and documented context. The hidden input identity is available through source review and is withheld from model features.

Build several maps using these four cases. Vary where the patch appears and how many runs happen at each location.

| Case | What the generator does | What the analyst should conclude |
|---|---|---|
| Hidden shared input | A and B use the same map version with an incorrect feature. Put some affected areas across region boundaries. | Find the area, verify the shared map, propose the missing dependency. |
| Uneven sampling | More runs occur near one point. The error probability stays the same. | Count rates per run. Extra mistakes alone give no reason to add a link. |
| Known condition | A documented condition raises each feed's error rate. Given that condition and reference truth, their errors are independent. | The starting model already explains the pattern. |
| Documented shared input | A and B use a shared product that the starting model already represents and accounts for. | Recognize the existing dependency. It earns no discovery credit. |

Include both truly safe and truly unsafe runs. Divide complete episodes into development, calibration and final test sets before fitting. Vary seeds and report outcomes by map or episode rather than treating nearby rows as independent replications.

## Compare three ways to investigate

1. **System model and source search.** The analyst gets the baseline control diagram and can query the same source records with no spatial leads. This tests whether the omission is easy to find by inspection.
2. **Region table.** Add counts and error rates in fixed regions. Use the same known conditions and analyst review budget.
3. **Spatial model.** For each run eligible for the confirmation check, record whether A and B were both wrong on that same run. Fit a Bayesian binomial model for these counts by location and documented condition. Use the number of eligible runs as the denominator, and compare a spatially smoothed estimate with a non-spatial model using the same conditions. Rank locations by posterior evidence that the joint-error rate exceeds the baseline by a prespecified amount. A BYM2 model is one candidate if there is enough time to fit and check it.

Kundana's bivariate LISA idea can show whether A's errors occur near B's errors. This can help explain a lead, but the primary outcome uses paired checks from the same run. To test whether reviewers benefit from the actual map, add an optional fourth arm with a plausible map from a different, matched simulation. Match run density and map presentation where possible. Freeze thresholds, model settings and review budgets before the final test.

For the synthetic null, generate additional maps with no omitted shared input while keeping the same sampling pattern and documented conditions. Check how often the procedure still flags a location on those maps. A posterior hotspot probability expresses model uncertainty about a location. Use the held-out null maps to measure how often the full procedure produces false leads.

Use the same provenance fields and investigation budget in every arm. If one person reviews all arms, use different matched maps, shuffle arm order, and conceal the expected cases until scoring. Record this as a small analyst exercise. A deterministic source-review script can provide a reproducible secondary comparison if human review time is limited.

## Check the finding and the rule

**Discovery passes** when the reviewer identifies the actual shared map, points to records showing that both checks used it, and connects it to the simulator's confirmation decision. Score the share of hidden dependencies found and the share of reviewed leads that fail that evidence check. Also record time or number of source records inspected. Finding a location alone earns no dependency credit.

**Revised constraint.** When both checks rely on the same map and their agreement is the only confirmation evidence, the simulator sends the case to review. Record the rule version, map version IDs and result. Give a second reviewer one case that should go to review and one that should pass the independence check. Ask them to replay the rule and explain the outcome. On held-out runs, report incorrect confirmations that passed, correct confirmations sent to review and overall review rate.

**What would change our conclusion?** If the region table or source search finds the same dependencies with similar effort, the study gives little support for adding spatial ML. If hotspots are detected but source records do not identify a dependency, report a spatial association. If the revised rule catches mistakes only by sending most runs to review, report that tradeoff. Synthetic cases can test discovery under known conditions, with transfer to AI infrastructure still open.

**Workshop choice before implementation.** Agree on the strongest baseline, how many leads an analyst may review per map, and what tradeoff between missed confirmation errors and added review would be worthwhile. Start with a laptop-sized pilot and repeat across several held-out maps once the procedure is fixed.
