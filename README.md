# Spatial dependency discovery

Can spatial evidence help an analyst find a shared input that a whole-system threat model missed? This Track 2 project compares three ways to prioritize records from a fictional offline simulator. A separate replay tests what happens after an analyst verifies the shared input.

## Start here

1. [Procedure](research/procedure.md) defines the experiment and its evaluation.
2. [Starting threat model](research/baseline-threat-model.md) is the analyst's starting document. The [scoring rubric](research/step-1-scoring-key.md) describes the synthetic cases and how to judge findings.
3. [Prior work](research/prior-work.md) explains the connection to whole-system security and assurance.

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

For the dense scan, repeat both scan commands with `--runs-per-episode 80` and new output directories. Bayesian and transition commands are in [Steps 3a and 3b](research/procedure.md#3a-spatial-and-temporal-methods).

For the civilian terrain test, save the public [MASS topo CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/MASS/topo.csv) and [Maungawhau elevation CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/datasets/volcano.csv) as `pilot-output/terrain-inputs/topo.csv` and `pilot-output/terrain-inputs/volcano.csv`, then run:

```powershell
python -m experiments.terrain_pilot --topo pilot-output/terrain-inputs/topo.csv --volcano pilot-output/terrain-inputs/volcano.csv --output pilot-output/terrain-results.json
```

## Blind review

Create fresh packets with `python -m experiments.blind_review setup blind-test`. Resume an existing trial with `python -m experiments.blind_review review blind-test trial-01`. After the trials, run `python -m experiments.blind_review score blind-test`. Keep the coordinator folder closed during review.

Generated results and blind-review files stay in ignored `pilot-output/` and `blind-test/` directories.
