# Phase 4 measurements

Command: `python backend/scripts/run_phase4.py --n 10000 --seeds 31 32 33 34 35`

10000 held-out crowd checkouts per run (confirmation placement), 5 seeds. Mean ± 95% t-interval across seeds. Paired = per-seed difference to the first row.

## Models (revenue per checkout)

| Configuration | RPT | Accept rate | Paired RPT diff |
|---|---|---|---|
| popularity | 1.335 ± 0.099 | 0.0646 ± 0.0032 | baseline |
| logistic regression | 1.575 ± 0.062 | 0.0803 ± 0.0032 | +0.240 ± 0.100 |
| gradient boosting | 1.602 ± 0.070 | 0.0819 ± 0.0040 | +0.268 ± 0.050 |
| Thompson sampling (lin_ts) | 1.558 ± 0.077 | 0.0810 ± 0.0038 | +0.223 ± 0.125 |

## Network learning (cold-start Thompson sampling)

| Configuration | RPT | Accept rate | Paired RPT diff |
|---|---|---|---|
| network on (shared model) | 1.454 ± 0.083 | 0.0742 ± 0.0044 | baseline |
| network off (one model per retailer) | 1.411 ± 0.101 | 0.0719 ± 0.0055 | -0.043 ± 0.043 |

## Consent (lin_ts)

| Configuration | RPT | Accept rate | Paired RPT diff |
|---|---|---|---|
| everyone consents | 1.558 ± 0.077 | 0.0810 ± 0.0038 | baseline |
| half contextual | 1.523 ± 0.105 | 0.0757 ± 0.0041 | -0.035 ± 0.046 |
| all contextual | 1.490 ± 0.081 | 0.0722 ± 0.0032 | -0.068 ± 0.062 |

## Creative and layout optimization (lin_ts)

| Configuration | RPT | Accept rate | Paired RPT diff |
|---|---|---|---|
| fixed plain card | 1.357 ± 0.056 | 0.0705 ± 0.0035 | baseline |
| optimized | 1.558 ± 0.077 | 0.0810 ± 0.0038 | +0.201 ± 0.059 |

Most shown treatments for mobile shoppers (all seeds): urgency+compact (11965), urgency+banner (3048), plain+compact (2577)

