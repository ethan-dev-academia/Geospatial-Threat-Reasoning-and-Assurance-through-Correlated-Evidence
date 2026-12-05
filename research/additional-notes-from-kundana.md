# Kundana's contributions

- **Evidence cards.** Give the human analyst a location, eligible run count, observed and expected joint errors, the rule that flagged the area, and the run IDs to inspect. Generate the card from structured data so a reviewer can reproduce it. Keep the suspected source open for the analyst to verify.
- **Uncertainty and controls.** If time allows, compare a Bayesian binomial spatial model with the distance-weighted baseline. Show its uncertainty and use null maps to measure false leads. Use an optional wrong-map comparison to test whether the correct spatial evidence helps.
- **Follow-ups.** Local Moran's I can describe neighboring errors. A temporary synthetic map-version error can test whether a time-series model adds a useful investigation window. The main outcome remains both checks being wrong on the same run.

The latest full proposal is in commit `a172d07`.
