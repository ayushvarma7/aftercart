# Logistic regression calibration report

Command: `python backend/scripts/train_lr.py --seed 21 --n-train 60000`

Training traffic: 60000 crowd sessions across all placements under the random policy, hidden rule_v1. Chronological split: 174819 train / 43705 validation. Regularization C chosen on validation log loss (grid: 0.03: 0.1697, 0.1: 0.1696, 0.3: 0.1697, 1.0: 0.1697, 3.0: 0.1697).

| Metric | Value |
|---|---|
| AUC | 0.7731 |
| Log loss | 0.1696 |
| Brier | 0.04295 |
| Brier of constant base rate | 0.04695 |
| ECE (10 equal-count bins) | 0.00221 |
| Train base accept rate | 0.0576 |

## Reliability (equal-count bins, validation)

| Bin | Mean predicted | Observed | n |
|---|---|---|---|
| 1 | 0.0064 | 0.0050 | 4371 |
| 2 | 0.0112 | 0.0089 | 4371 |
| 3 | 0.0157 | 0.0151 | 4371 |
| 4 | 0.0203 | 0.0204 | 4371 |
| 5 | 0.0263 | 0.0302 | 4371 |
| 6 | 0.0325 | 0.0387 | 4370 |
| 7 | 0.0412 | 0.0416 | 4370 |
| 8 | 0.0545 | 0.0597 | 4370 |
| 9 | 0.0779 | 0.0764 | 4370 |
| 10 | 0.1975 | 0.1970 | 4370 |
