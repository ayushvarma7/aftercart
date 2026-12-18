# Learning, cold start, drift and shopper-layer experiments

Command: `python backend/scripts/run_experiments.py --seed 41 --n 40000 --offset 60000`

## Learning curves and regret

Rolling revenue per transaction (RPT) per 2,000 checkouts, and mean regret per 1,000 checkouts over the final window.

| Policy | RPT (95% CI) | Regret / 1k, final window | RPT at 2k | RPT at 10k | RPT at 40k |
|---|---|---|---|---|---|
| random | 0.404 (0.376 to 0.433) | 1233 | 0.461 | 0.453 | 0.393 |
| popularity | 1.056 (1.003 to 1.113) | 226 | 1.107 | 1.204 | 0.816 |
| logistic | 1.207 (1.153 to 1.260) | 125 | 1.498 | 1.258 | 0.891 |
| eps_greedy | 1.106 (1.053 to 1.157) | 198 | 1.262 | 1.096 | 0.932 |
| lin_ts_cold | 1.164 (1.107 to 1.211) | 130 | 1.397 | 1.214 | 0.935 |
| lin_ts | 1.191 (1.141 to 1.244) | 121 | 1.460 | 1.264 | 0.918 |
| lin_ts_discounted | 1.183 (1.130 to 1.235) | 136 | 1.460 | 1.175 | 0.924 |

## Per-shopper layer ablation

Paired relative lift of RPT with the affinity/fatigue layer on vs off, same traffic and random draws.

| World | RPT off | RPT on | Lift (95% CI) |
|---|---|---|---|
| taste_sd=0.5 | 1.266 | 1.267 | +0.0% (-1.0% to +1.0%) |
| taste_sd=0.9 | 1.388 | 1.404 | +1.1% (-0.0% to +2.4%) |

## Cold start

A new offer (true appeal +1.2 logit, $18 payout) is launched after 8000 warm-up checkouts. 'Opportunities' are checkouts where it was eligible. Correct rank = policy mean rank within 0.5 of the true rank (windows of 100).

| Policy | Mean rank, first 100 opps | Opportunities to correct rank | Share shown, first 500 opps |
|---|---|---|---|
| eps_greedy | 5.18 | 4100 | 0.8% |
| lin_ts_cold | 2.75 | 300 | 35.0% |
| lin_ts | 5.19 | 7800 | 6.4% |

## Drift (rule_v1 to rule_v2)

Efficiency = realised revenue / oracle expected revenue per 1,000-checkout window. Switch after 20000 checkouts. Recovery = checkouts after the switch until efficiency is back within 95% of its pre-drift level.

| Policy | Pre-drift efficiency | Worst post-drift window | Recovery (checkouts) |
|---|---|---|---|
| logistic | 89.3% | 53.4% | not within horizon |
| popularity | 74.5% | 49.2% | 5000 |
| eps_greedy | 79.7% | 58.6% | 5000 |
| lin_ts | 84.6% | 51.2% | 5000 |
| lin_ts_discounted | 87.5% | 52.4% | 5000 |
