# Spatial dependency discovery

Can spatial analysis help an analyst find a dependency missed by a whole-system threat model? This project compares a run log, regional error rates, and spatial evidence using synthetic review cases. Reviewers verify any proposed dependency against source records.

- [Procedure](research/procedure.md) defines the experiment.
- [Progress](progress.md) records results, decisions, and open questions.
- [Experiments](experiments/) contains the runnable Python modules.

## Run from the repository root

Use Python 3.11 or later. The experiments use the standard library.

| Task | Command |
|---|---|
| Generate a pilot | `python -m experiments.pilot --output pilot-output/new-pilot` |
| Resume an existing blind trial | `python -m experiments.blind_review review blind-test trial-01` |
| Score a completed blind review | `python -m experiments.blind_review score blind-test` |
| Generate the refined study | `python -m experiments.study --output pilot-output/refined-study` |
| Compare spatial and temporal alerts | `python -m experiments.scan_evaluation --output pilot-output/scan-study` |
| Second-order smoothing and third-order covariance fits | `python -m experiments.higher_order --side 10 --output pilot-output/higher-order-10x10` |
| Space-time transition model | `python -m experiments.transition --output pilot-output/transition-10x10` |
| Write every Moran's I value | `python -m experiments.morans_report <higher-order.json ...> --transition <transition.json> --output research/morans-i.md` |

See [Step 3a](research/procedure.md#3a-spatial-and-temporal-methods) for the Bayesian model and [the real-terrain test](progress.md#real-terrain-stress-test) for its public inputs. The ignored `pilot-output/` folder stores generated results. The ignored `blind-test/` folder stores review packets, answer keys, and saved responses.
