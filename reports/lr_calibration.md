# Logistic regression calibration report

Command: `python backend/scripts/train_lr.py --seed 21 --n-train 60000`

Training traffic: 60000 crowd sessions across all placements under the random policy, hidden rule_v1. Chronological split: 177443 train / 44361 validation. Regularization C chosen on validation log loss (grid: 0.03: 0.1353, 0.1: 0.1353, 0.3: 0.1353, 1.0: 0.1353, 3.0: 0.1353).

| Metric | Value |
|---|---|
| AUC | 0.7748 |
| Log loss | 0.1353 |
| Brier | 0.03259 |
| Brier of constant base rate | 0.03508 |
| ECE (10 equal-count bins) | 0.00241 |
| Train base accept rate | 0.0453 |

## Reliability (equal-count bins, validation)

| Bin | Mean predicted | Observed | n |
|---|---|---|---|
| 1 | 0.0045 | 0.0041 | 4437 |
| 2 | 0.0081 | 0.0074 | 4436 |
| 3 | 0.0115 | 0.0104 | 4436 |
| 4 | 0.0150 | 0.0169 | 4436 |
| 5 | 0.0196 | 0.0223 | 4436 |
| 6 | 0.0244 | 0.0252 | 4436 |
| 7 | 0.0314 | 0.0307 | 4436 |
| 8 | 0.0411 | 0.0331 | 4436 |
| 9 | 0.0608 | 0.0570 | 4436 |
| 10 | 0.1600 | 0.1560 | 4436 |
