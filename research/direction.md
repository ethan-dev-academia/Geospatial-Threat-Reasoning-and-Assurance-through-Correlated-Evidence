# Research direction

**Core question.** Can spatial ML help an analyst find an omitted relationship in a credible threat model, and can that relationship change a rule a reviewer can check?

## What the method should reveal

In the [simulator example](examples.md), the threat model already represents A sending a report to B. The missing relationship is that **one physical map affects both checks**. The run log records cases in time order. Plotting them by location can show that mistakes from different runs repeatedly occur close together.

The research move is to compare what the system diagram makes visible with what the spatial pattern suggests. Start from a model that includes known shared causes. Ask whether the spatial view brings a specific omitted relationship to an analyst's attention. A region-by-region error table is a baseline. Spatial ML earns its place if it helps detect a useful pattern beyond that baseline, such as one that crosses preset boundaries.

## What counts as progress

1. **Discovery.** The method flags an area with more wrong confirmations than expected given run volume and known conditions.
2. **Explanation.** The analyst checks which inputs the affected runs share and considers other explanations. A cluster alone leaves the cause open.
3. **Constraint.** The analyst changes a specific control rule, and another reviewer can check the evidence and reproduce the resulting decision.

If the baseline already identifies the dependency or a simple regional comparison works as well, report that. A human should choose the candidate dependency and judge whether the evidence supports changing the rule. A post-quantum signature could authenticate the evidence record if long-term verification matters. [NIST ML-DSA standard](https://csrc.nist.gov/pubs/fips/204/final)

## Kundana's additions

Use a Bayesian spatial model to rank leads by how strongly the data support excess same-run joint errors. Add a wrong-map comparison if reviewer time permits. Keep bivariate LISA as an optional explanation of nearby error patterns. If the main experiment works, a time-window extension could use a temporary synthetic map-version error to ask when the dependency first appears. EGARCH and LLM semantic entropy remain exploratory. They need their own validation and success criteria. See [Kundana's full notes](additional-notes-from-kundana.md).
