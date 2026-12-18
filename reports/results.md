# Policy comparison (identical replayed traffic)

Command: `python backend/scripts/run_comparison.py --policies random popularity logistic eps_greedy lin_ts lin_ts_cold lin_ts_discounted --n 40000 --offset 60000 --seed 31 --rule rule_v1`

Same crowd contexts and common random numbers for every policy; each policy starts from a fresh engine. RPT = revenue per transaction (mean payout earned per checkout, including show-nothing as 0). CIs are 95% percentile bootstrap (400 resamples); lift is a paired bootstrap against random.

| Policy | Accept rate (95% CI) | RPT (95% CI) | Lift vs random (95% CI) | Show-nothing | Explore | Mean regret | p95 ms |
|---|---|---|---|---|---|---|---|
| random | 2.9% (2.7% to 3.1%) | 0.415 (0.389 to 0.441) | baseline | 1.0% | 99.0% | 1.396 | 0.11 |
| popularity | 4.9% (4.7% to 5.1%) | 1.058 (1.009 to 1.105) | +155.0% (+138.2% to +170.5%) | 18.0% | 0.0% | 0.339 | 0.11 |
| logistic | 6.5% (6.2% to 6.7%) | 1.248 (1.195 to 1.297) | +200.7% (+181.5% to +220.3%) | 3.9% | 0.0% | 0.132 | 0.13 |
| eps_greedy | 6.0% (5.7% to 6.2%) | 1.128 (1.078 to 1.178) | +171.8% (+153.6% to +189.6%) | 8.7% | 1.5% | 0.280 | 0.13 |
| lin_ts | 6.5% (6.2% to 6.7%) | 1.246 (1.192 to 1.297) | +200.3% (+181.6% to +219.9%) | 4.5% | 6.7% | 0.141 | 2.22 |
| lin_ts_cold | 6.2% (5.9% to 6.4%) | 1.205 (1.153 to 1.253) | +190.4% (+172.5% to +209.2%) | 3.6% | 16.0% | 0.192 | 2.20 |
| lin_ts_discounted | 6.4% (6.2% to 6.7%) | 1.220 (1.169 to 1.269) | +194.0% (+176.3% to +212.9%) | 5.6% | 9.7% | 0.163 | 2.22 |

Mean regret is oracle expected revenue minus chosen expected revenue per checkout, computed with the hidden rule (simulation only).
