# Weekend plan

**Goal.** Show one complete chain from a pattern in run records to a supported change in a whole-system control rule.

1. **Lock the baseline.** Draw A, B, the confirmation decision and the known shared inputs. Write down which dependencies the baseline represents before looking at the evaluation runs. Use a fictional simulator or its fictional AI monitoring analogue.
2. **Build the run log.** Use a reproducible synthetic dataset. Record a run ID, time, fictional location, confirmation outcome, separate reference outcome and source versions. Keep source versions available for human review. Hold out whole runs or episodes before fitting.
3. **Compare ways of finding the pattern.** Start with same-run joint mistakes per eligible run in preset regions, accounting for documented conditions. Compare a Bayesian spatial model that can find patterns crossing those boundaries and express uncertainty where few runs occurred. Include busy regions with ordinary error rates and maps with no omitted dependency. If review time allows, compare against a plausible wrong map as well.
4. **Review the proposed dependency.** Give the analyst the flagged locations and source records. Ask what supports a shared input, what other explanations fit, and whether the pattern holds in held-out runs. Count supported discoveries and false leads. The synthetic setup supplies ground truth for scoring.
5. **Replay the rule.** Save one case with its evidence, source version IDs, original rule, revised rule and decision. A second reviewer should be able to reproduce whether it goes to review and challenge whether the evidence supports the revised rule.

**For judges.** Show the time-ordered log beside the same cases on a physical map. Then show the missing link added to the control diagram and one decision it changes. Keep the claim proportional to what the synthetic test establishes. The official rubric scores impact and innovation, execution quality, and presentation and clarity. [Apart Research sprint guidelines](https://apartresearch.com/sprints/threat-intelligence-threat-modelling-2026)
