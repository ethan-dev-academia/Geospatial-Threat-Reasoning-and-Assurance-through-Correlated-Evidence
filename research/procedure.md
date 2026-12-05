# Procedure: Find a missing dependency with spatial geometry

**Question.** Can the physical geometry of errors help an analyst find a dependency missing from a whole-system threat model, and can that finding support a review rule someone else can check?

**Dependency.** A dependency is a relationship where a component's result relies on another component, a shared input, or an operating condition. In this experiment, A and B both depend on the same terrain map if a change to that map can affect both checks. The dependency is *missing* if the starting threat model does not represent that shared input. Mistakes clustered in the same area give us a clue. The source records show whether the checks actually used the same map.

## 1. Freeze the starting threat model

Use the fictional, offline missile-defense training simulator. Two components, A and B, produce checks of a simulated label. The simulator treats their agreement as independent confirmation. Draw the components, their known inputs and the confirmation step. In the hidden-dependency cases, leave one shared synthetic terrain map out of this starting diagram. Save a separate answer key with the true dependencies and expected outcomes.

## 2. Generate the run log

Use fictional coordinates and a fixed seed. For each run, save its ID, episode, time, location, both check outcomes, and the simulator's separate reference outcome. Save the map versions A and B used in a source log. Use the reference to label whether both checks were wrong **on the same run**.

Create four types of case:

| Case | What to generate |
|---|---|
| Hidden shared map | Both checks use the same map with a misplaced feature. The affected area crosses two preset regions. |
| Uneven sampling | More runs occur in one area. The probability of error stays the same. |
| Known condition | Errors cluster where a condition documented in the starting model affects both checks. |
| Known shared map | Both checks use a shared map that the starting model already records and accounts for. |

Generate multiple maps for each case. Split by map before fitting so the final test contains unseen maps. Use development maps to choose settings and calibration maps to fix thresholds and the number of leads to show.

## 3. Prepare three views of the same runs

1. **Time-ordered log.** Show cases in the order they happened, with locations and outcomes.
2. **Region table.** Show the number and rate of same-run joint mistakes in each preset region.
3. **Physical geometry.** Plot runs at their coordinates and estimate joint error rates using nearby runs. Start with a distance-weighted estimate. Use all eligible runs in the denominator and show when an area has sparse evidence. Compare against the expected rate after accounting for documented conditions. Look for patterns that cross the preset boundaries.

Use the same underlying data and access to source records in all three views. If time allows, add Kundana's Bayesian model to estimate uncertainty around spatial leads. A plausible wrong map is an optional control for whether reviewers use the actual geometry.

**Make each flag explainable.** Generate a fixed-format evidence card with the area, eligible run count, observed joint mistakes, expected count given documented conditions, spatial estimate, flag threshold, and run IDs. Include an uncertainty interval if the estimator supports one. Show the baseline and spatial estimates side by side. These are model comparisons. Percentages attributed to a shared cause would require separate evidence. The card gives the human analyst a place to look. The analyst identifies the shared input by inspecting source records.

## 4. Run the analyst review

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
