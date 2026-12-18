# Logistic regression calibration report

Command: `python backend/scripts/train_lr.py --seed 21 --n-train 60000`

Training traffic: 60000 crowd contexts under the random policy, hidden rule_v1. Chronological split: 47566 train / 11892 validation. Regularization C chosen on validation log loss (grid: 0.03: 0.1073, 0.1: 0.1067, 0.3: 0.1067, 1.0: 0.1066, 3.0: 0.1066).

| Metric | Value |
|---|---|
| AUC | 0.7601 |
| Log loss | 0.1066 |
| Brier | 0.02396 |
| Brier of constant base rate | 0.02570 |
| ECE (10 equal-count bins) | 0.00428 |
| Train base accept rate | 0.0348 |

## Reliability (equal-count bins, validation)

| Bin | Mean predicted | Observed | n |
|---|---|---|---|
| 1 | 0.0045 | 0.0050 | 1190 |
| 2 | 0.0071 | 0.0118 | 1190 |
| 3 | 0.0096 | 0.0076 | 1189 |
| 4 | 0.0127 | 0.0101 | 1189 |
| 5 | 0.0164 | 0.0177 | 1189 |
| 6 | 0.0208 | 0.0126 | 1189 |
| 7 | 0.0269 | 0.0177 | 1189 |
| 8 | 0.0348 | 0.0235 | 1189 |
| 9 | 0.0463 | 0.0446 | 1189 |
| 10 | 0.1139 | 0.1127 | 1189 |
