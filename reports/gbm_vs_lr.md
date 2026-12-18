# GBM vs logistic regression (offline, same validation split)

Command: `python backend/scripts/train_gbm.py --seed 21 --n-train 60000`

174819 train / 43705 validation rows from random-exploration funnel traffic.

| Model | AUC | Log loss | Brier | ECE |
|---|---|---|---|---|
| Logistic regression | 0.7731 | 0.1696 | 0.04295 | 0.00221 |
| GBM + isotonic | 0.7711 | 0.1701 | 0.04301 | 0.00229 |
