# Kundana's contributions

- **Evidence cards.** Give the human analyst a location, eligible run count, observed and expected joint errors, the rule that flagged the area, and the run IDs to inspect. Generate the card from structured data so a reviewer can reproduce it. Keep the suspected source open for the analyst to verify.
- **Spatial methods** ([procedure step 3a](procedure.md#3a-spatial-and-temporal-methods)). A Bayesian binomial spatial model with separate posteriors for A and B and their cross-correlation ρ_AB, compared with the distance-weighted baseline. Global Moran's I checks the autocorrelation before fitting and on the residuals after. Bivariate LISA on each posterior draw ranks leads by cluster probability. Permutation nulls measure false leads. An optional wrong-map comparison tests whether the correct spatial evidence helps.
- **Temporal methods.** ARIMA–EGARCH on residual joint mistakes finds the time window of a temporary shared map-version error. A GARCH on the detection model's output checks that its flags are stable. The main outcome remains both checks being wrong on the same run.

The latest full proposal is in commit `a172d07`.
