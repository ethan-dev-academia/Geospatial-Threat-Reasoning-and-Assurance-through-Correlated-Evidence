# Geospatial (GeoAI) Threat Reasoning and Assurance via Correlated Evidence

Can spatial evidence help an analyst find a shared input that a whole-system threat model missed? This Track 2 project compares three ways to prioritize records from a fictional offline simulator.

LLM Disclosure: Claude Code (Opus 5.5) Supported Documentation and Code Cleanup Efforts

## Overview

- [Procedure](research/procedure.md) covers the threat model, experiment, and scoring.
- [Evaluation](experiments/evaluation/) contains the ranking, alert, and civilian terrain comparisons.
- [Models](experiments/models/) contains the Bayesian fits and diagnostic report generator.
- [Review](experiments/review/) contains the simulator pilot, blind-review interface, and scoring.

## Selected result

At a budget of 20 records per map, spatial ranking found evidence on 8 of 20 maps with temporary sharing, compared with 1 for regions and 0 for the error log. On persistent cases, regions and the error log each found 19 of 20, compared with 15 for spatial ranking. These are automated ranking results. The two study commands below regenerate the source tables.

## Reproduce the main synthetic results

Run these commands from root using Python 3.11 (or later). Choose a new output directory if repeating the pilot.

```powershell
python -m experiments.review.pilot --output pilot-output/review-pilot --seed 42
python -m experiments.evaluation.study --output pilot-output/review-study-8080 --seed 8080 --replicates 8
python -m experiments.evaluation.study --output pilot-output/review-study-9121 --seed 9121 --replicates 12
python -m experiments.evaluation.scan_evaluation --output pilot-output/review-scan-43000 --seed 43000
python -m experiments.evaluation.scan_evaluation --output pilot-output/review-scan-58000 --seed 58000
```

| Check | Generated table | How to read it |
|---|---|---|
| Rule replay | `review-pilot/coordinator/scoring-key.csv` | Sum wrong confirmations before and after the rule for the three `test` maps with case `hidden_shared`. Additional reviews include correct cases. |
| Record prioritization | `review-study-*/rankings.csv` | Count nonempty ranks by case and method across both batches. A rank is the first qualifying record within 20 inspections. |
| Alerts | `review-scan-*/scans.csv` | Sum alerts by case and scan across both batches. Each map appears under every method. |

For the dense scan, repeat both scan commands with `--runs-per-episode 80` and new output directories. Bayesian and transition commands are in [Steps 3a and 3b](research/procedure.md#3a-spatial-and-temporal-methods).

For the civilian terrain test, save the public [MASS topo CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/MASS/topo.csv) and [Maungawhau elevation CSV](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/datasets/volcano.csv) as `pilot-output/terrain-inputs/topo.csv` and `pilot-output/terrain-inputs/volcano.csv`, then run:

```powershell
python -m experiments.evaluation.terrain_pilot --topo pilot-output/terrain-inputs/topo.csv --volcano pilot-output/terrain-inputs/volcano.csv --output pilot-output/terrain-results.json
```

## Blind review

Create fresh packets with `python -m experiments.review.blind_review setup blind-test`. Resume an existing trial with `python -m experiments.review.blind_review review blind-test trial-01`. After the trials, run `python -m experiments.review.blind_review score blind-test`. Keep the coordinator folder closed during review.

Generated results and blind-review files stay in ignored `pilot-output/` and `blind-test/` directories.
