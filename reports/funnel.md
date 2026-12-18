# Funnel results

Command: `python backend/scripts/run_funnel.py --n 10000 --seeds 31 32 33 34 35 --policy lin_ts`

10000 crowd sessions per seed, 5 seeds, mean and 95% t-interval across seeds. Net = offer revenue minus the retailer margin lost on abandoned checkouts (12% of basket).

| Configuration | Offer revenue / session | Net / session | Abandon rate | Offers shown |
|---|---|---|---|---|
| confirmation only (v1) | 1.317 ± 0.082 | 1.317 ± 0.082 | 0.0000 ± 0.0000 | 0.97 ± 0.01 |
| confirmation x3 sequence | 1.873 ± 0.119 | 1.873 ± 0.119 | 0.0000 ± 0.0000 | 2.10 ± 0.05 |
| all placements, no guardrail | 3.672 ± 0.109 | 3.287 ± 0.087 | 0.0170 ± 0.0012 | 3.66 ± 0.03 |
| all placements, guardrail on | 3.393 ± 0.247 | 3.161 ± 0.218 | 0.0112 ± 0.0019 | 3.35 ± 0.12 |

## Accept rate by placement (per offer shown)

| Configuration | Cart | Payment | Confirmation | Order status |
|---|---|---|---|---|
| confirmation only (v1) | 0.0000 | 0.0000 | 0.0719 | 0.0000 |
| confirmation x3 sequence | 0.0000 | 0.0000 | 0.0511 | 0.0000 |
| all placements, no guardrail | 0.0601 | 0.0895 | 0.0574 | 0.0203 |
| all placements, guardrail on | 0.0754 | 0.1014 | 0.0537 | 0.0179 |
