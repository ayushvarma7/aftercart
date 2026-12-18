# Funnel results

Command: `python backend/scripts/run_funnel.py --n 10000 --seeds 31 32 33 34 35 --policy lin_ts`

10000 crowd sessions per seed, 5 seeds, mean and 95% t-interval across seeds. Net = offer revenue minus the retailer margin lost on abandoned checkouts (12% of basket).

| Configuration | Offer revenue / session | Net / session | Abandon rate | Offers shown |
|---|---|---|---|---|
| confirmation only (v1) | 1.543 ± 0.091 | 1.543 ± 0.091 | 0.0000 ± 0.0000 | 0.98 ± 0.01 |
| confirmation x3 sequence | 2.276 ± 0.136 | 2.276 ± 0.136 | 0.0000 ± 0.0000 | 2.18 ± 0.05 |
| all placements, no guardrail | 4.490 ± 0.113 | 4.139 ± 0.121 | 0.0157 ± 0.0009 | 3.73 ± 0.04 |
| all placements, guardrail on | 4.310 ± 0.199 | 4.087 ± 0.183 | 0.0105 ± 0.0024 | 3.50 ± 0.11 |

## Accept rate by placement (per offer shown)

| Configuration | Cart | Payment | Confirmation | Order status |
|---|---|---|---|---|
| confirmation only (v1) | 0.0000 | 0.0000 | 0.0822 | 0.0000 |
| confirmation x3 sequence | 0.0000 | 0.0000 | 0.0599 | 0.0000 |
| all placements, no guardrail | 0.0747 | 0.1097 | 0.0685 | 0.0230 |
| all placements, guardrail on | 0.0892 | 0.1266 | 0.0644 | 0.0222 |
