# Spatial dependency discovery

Can spatial evidence help an analyst find a shared input that a whole-system threat model missed? This Track 2 project compares three ways to prioritize records from a fictional offline simulator. A separate replay tests what happens after an analyst verifies the shared input.

## Start here

1. [Results snapshot](results/summary.csv) records the key counts with experiment and output names. [Progress](progress.md) gives the comparisons and caveats in more detail.
2. [Procedure](research/procedure.md) describes the protocol. The [starting threat model](research/baseline-threat-model.md) is the analyst's starting document. The [scoring rubric](research/step-1-scoring-key.md) describes the synthetic cases.

**Main finding.** Spatial ranking surfaced a shared-source joint error on 8 of 20 temporary-dependency maps within 20 record inspections. The region table found 1 of 20 and the error log found 0. The simpler rankings found more persistent cases. These results measure automated record prioritization. The human comparison remains incomplete, and the rule replay assumes that the shared source has already been verified.

## Reproduce the main synthetic results

Run these commands from the repository root using Python 3.11 or later. The experiments use the standard library. Choose a new output directory if repeating the pilot.

```powershell
python -m experiments.pilot --output pilot-output/review-pilot --seed 42
python -m experiments.study --output pilot-output/review-study-8080 --seed 8080 --replicates 8
python -m experiments.study --output pilot-output/review-study-9121 --seed 9121 --replicates 12
python -m experiments.scan_evaluation --output pilot-output/review-scan-43000 --seed 43000
python -m experiments.scan_evaluation --output pilot-output/review-scan-58000 --seed 58000
```

| Check | Generated table | How to read it |
|---|---|---|
| Rule replay | `review-pilot/coordinator/scoring-key.csv` | Sum wrong confirmations before and after the rule for the three `test` maps with case `hidden_shared`. Additional reviews include correct cases. |
| Record prioritization | `review-study-*/rankings.csv` | Count nonempty ranks by case and method across both batches. A rank is the first qualifying record within 20 inspections. |
| Alerts | `review-scan-*/scans.csv` | Sum alerts by case and scan across both batches. Each map appears under every method. |

For the dense scan, repeat both scan commands with `--runs-per-episode 80` and new output directories. See [the terrain test](progress.md#real-terrain-stress-test) for public input links. Bayesian and transition commands are in [Steps 3a and 3b](research/procedure.md#3a-spatial-and-temporal-methods). [Moran's I tables](research/morans-i.md) are a diagnostic snapshot. The newer matched-shuffle rerun is recorded in [Progress](progress.md#fresh-step-3b-rerun).

## Blind review

Create fresh packets with `python -m experiments.blind_review setup blind-test`. Resume an existing trial with `python -m experiments.blind_review review blind-test trial-01`. After the trials, run `python -m experiments.blind_review score blind-test`. Keep the coordinator folder closed during review.

Generated results and blind-review files stay in ignored `pilot-output/` and `blind-test/` directories.
