# Transaction Moment Engine

> **Disclaimer.** This is an independent learning project. It is inspired by the publicly described
> "Transaction Moment" model of e-commerce offers (popularized by companies such as Rokt). It is a
> simplified simulation and is not affiliated with or endorsed by any company. It uses no
> proprietary data, code, branding or internal details. All retailers, advertisers and offers are
> fictional.

When a shopper clicks "Pay", there is a short window before the confirmation page loads. This
project builds a small real-time engine that uses that moment to show **one** relevant extra offer,
learns from accept and decline clicks, and explains every choice. The centerpiece is a working
checkout website, so you can watch offers change with the order, the hour, the device and the
shopper's history, and watch the model update after each click.

| | |
|---|---|
| ![Offer and explanation](docs/img/offer-why.png) | ![Watch it learn](docs/img/learned.png) |

More screenshots: [storefront](docs/img/store.png), [light theme](docs/img/store-light.png), [home](docs/img/home.png), [checkout](docs/img/checkout.png), [insights](docs/img/insights.png).

## What is in it

- **Decision engine** (`backend/src/tme/core`): eligibility rule chain (vertical match, retailer exclusions, already converted, frequency cap, budget, pacing), feature crosses, policy scoring, a per-shopper affinity and fatigue layer, expected-value selection with a relevance floor and a show-nothing option, propensity logging, a 40 ms timeout with a popularity fallback, and an explanation payload.
- **Policies**: random, popularity, frozen logistic regression, epsilon-greedy (online logistic), and linear Thompson sampling (warm start from the logistic model, optional discounting for drift).
- **FastAPI service** with SQLite logging, shopper and journey endpoints, feedback that returns a "what I learned" diff, live metrics over SSE, and a simulator control plane.
- **Website** (React, TypeScript, Vite, Tailwind): five themed fictional storefronts, cart, a checkout with clearly fake payment fields, confirmation page with the offer card, a "Why this offer?" panel, a "Watch it learn" diff, shopper switcher, time travel, device and policy controls, a journey timeline, and an insights page with live metrics and a crowd runner (drift and cold-start buttons included).
- **Simulator** (`backend/src/tme_sim`): replays 100k checkouts built from real order histories. Shoppers accept or ignore according to a **hidden rule** the service never imports (enforced by import-linter). Common random numbers make policy comparisons paired.
- **Measurement**: bootstrap CIs, oracle regret, learning curves, cold start, drift, off-policy evaluation (IPS, SNIPS, DR), an A/B harness with MDE.

## Architecture

```mermaid
flowchart LR
  subgraph Web["web (React)"]
    UI[Storefronts, checkout, confirmation]
    INS[Insights]
  end
  subgraph API["tme (FastAPI service)"]
    R[routes: decide, feedback, shoppers, metrics, sim]
    E[Engine: eligibility, features, policy, shopper layer, selection]
    P[(Policies: random, popularity, logistic, eps-greedy, LinTS)]
    DB[(SQLite: orders, decisions, feedback)]
  end
  subgraph Sim["tme_sim (never imported by tme)"]
    H[Hidden rule v1 / v2]
    C[Crowd runner]
  end
  D[(Online Retail II, cleaned and mapped)]
  UI -->|POST /v1/decide, /v1/feedback| R
  INS -->|SSE /v1/metrics/stream| R
  R --> E --> P
  E --> DB
  C -->|replays contexts| E
  C -->|outcome| H
  D --> C
  M[tme_server.main: composition root] --> R
  M --> C
```

`tme_server` is the only place that wires the service to the simulator, through a `SimController` protocol.

## Run it

Needs Python 3.12 and Node 22.

```bash
make setup data train      # venv, download and clean the data, train the logistic model
make serve                 # API on :8000
make web                   # website on :5173 (proxies /v1 to :8000)
```

Or with Docker (first start downloads the dataset and trains the model inside the container, a few minutes):

```bash
docker compose up          # website on :8080 (set WEB_PORT to change), API on :8000
```

Other targets: `make test`, `make gates` (everything CI runs except the browser tests), `make e2e`, `make experiments`, `make ope`, `make load`.

## Data

Real data: UCI Online Retail II (CC BY 4.0), downloaded by `tme_data/download.py` into gitignored `data/raw/` and treated as untrusted input (https only, size cap, hash recorded). After cleaning there are 36,594 orders from 5,852 shoppers (full table in [docs/DATA_CARD.md](docs/DATA_CARD.md)). Shopper IDs are hashed. If the download fails the pipeline falls back to a documented synthetic generator (used in unit tests).

What is real and what is made up: the shopper population, order counts, repeat cadence and calendar dates are real. Verticals, devices, hours, the product catalogs, offers, payouts and the **accept behaviour** are synthetic. There is no public dataset of post-purchase offer responses, so acceptance comes from the hidden rule. Every result below measures how well the system learns *that* simulated world, not real shopper behaviour.

## Results

All numbers come from the commands shown (Apple M4, 10 cores, macOS 26.6, Python 3.12, scikit-learn 1.10, seeds fixed). Raw outputs are in [`reports/`](reports). Traffic: crowd contexts 60,000 to 100,000 (the logistic model trains on contexts before 60,000), hidden rule v1, 40,000 checkouts, identical contexts and random draws for every policy. RPT is revenue per transaction (mean advertiser payout per checkout, show-nothing counts as 0). CIs are 95% bootstrap.

### Policy comparison

`python backend/scripts/run_comparison.py --policies random popularity logistic eps_greedy lin_ts lin_ts_cold lin_ts_discounted --n 40000 --offset 60000 --seed 31`

| Policy | Accept rate | RPT (95% CI) | Lift vs random (95% CI) | Show-nothing | Mean regret | p95 engine ms |
|---|---|---|---|---|---|---|
| random | 2.9% | 0.415 (0.389 to 0.441) | baseline | 1.0% | 1.396 | 0.11 |
| popularity | 4.9% | 1.058 (1.009 to 1.105) | +155% (+138% to +171%) | 18.0% | 0.339 | 0.11 |
| logistic (frozen) | 6.5% | 1.248 (1.195 to 1.297) | +201% (+182% to +220%) | 3.9% | 0.132 | 0.13 |
| eps_greedy | 6.0% | 1.128 (1.078 to 1.178) | +172% (+154% to +190%) | 8.7% | 0.280 | 0.13 |
| lin_ts (warm start) | 6.5% | 1.246 (1.192 to 1.297) | +200% (+182% to +220%) | 4.5% | 0.141 | 2.22 |
| lin_ts_cold | 6.2% | 1.205 (1.153 to 1.253) | +190% (+173% to +209%) | 3.6% | 0.192 | 2.20 |
| lin_ts_discounted | 6.4% | 1.220 (1.169 to 1.269) | +194% (+176% to +213%) | 5.6% | 0.163 | 2.22 |

The oracle (best eligible offer under the hidden rule) earns 2.269 RPT on the earlier baseline sample ([`reports/baselines_m1.json`](reports/baselines_m1.json)), so the best policies capture roughly half of the available value. Thompson sampling does **not** beat the frozen logistic model here: with a warm start from that model and a world that is stationary within a run, there is little left to learn. Its value shows up in cold start and drift, below.

### Logistic model calibration

`python backend/scripts/train_lr.py --seed 21 --n-train 60000` ([report](reports/lr_calibration.md))

AUC 0.760, Brier 0.02396 (constant base rate: 0.02570), ECE 0.0043 on a chronological validation split.

### Learning curves, cold start, drift, shopper layer

`python backend/scripts/run_experiments.py --seed 41 --n 40000 --offset 60000` ([full report](reports/experiments.md))

Cold start: a new offer (true appeal +1.2 logit, $18 payout) launches after 8,000 checkouts.

| Policy | Mean rank of the new offer, first 100 opportunities (1 = best) | Opportunities until correct rank | Share shown, first 500 |
|---|---|---|---|
| eps_greedy | 5.18 | 4100 | 0.8% |
| lin_ts_cold | 2.75 | 300 | 35.0% |
| lin_ts (warm) | 5.19 | 7800 | 6.4% |

The cold-start prior (no warm start, wide uncertainty) finds the new offer fastest. The warm-started model is confident and slow to notice it.

Drift: at checkout 20,000 the hidden rule switches to v2 (parking collapses, delivery offers rise in the evening). Efficiency is realised revenue divided by oracle expected revenue per 1,000 checkouts.

| Policy | Pre-drift efficiency | Worst post-drift window | Recovery to 95% of pre-drift (checkouts) |
|---|---|---|---|
| logistic (frozen) | 89.3% | 53.4% | not within horizon |
| popularity | 74.5% | 49.2% | 5000 |
| eps_greedy | 79.7% | 58.6% | 5000 |
| lin_ts | 84.6% | 51.2% | 5000 |
| lin_ts_discounted | 87.5% | 52.4% | 5000 |

The frozen model never recovers, as expected. The online learners recover at the resolution of the measurement (5,000 checkouts); discounting gave a higher pre-drift level but **no measurable faster recovery** in this run.

Per-shopper affinity and fatigue layer, paired on identical traffic:

| World | RPT off | RPT on | Lift (95% CI) |
|---|---|---|---|
| taste_sd=0.5 | 1.266 | 1.267 | +0.0% (-1.0% to +1.0%) |
| taste_sd=0.9 | 1.388 | 1.404 | +1.1% (-0.0% to +2.4%) |

### Off-policy evaluation

Logging policy: uniform random over eligible offers. Targets: the logistic and popularity policies (deterministic). `python backend/scripts/run_ope.py --n 40000 --offset 60000 --seed 51` ([ope.json](reports/ope.json)). Truth is the target's expected revenue per checkout under the hidden rule on the same state trajectory. DR uses the model's own P(accept) times payout as the reward model.

| Target | Truth | IPS (95% CI) | SNIPS (95% CI) | DR (95% CI) |
|---|---|---|---|---|
| logistic | 1.707 | 1.805 (1.624 to 2.026) | 1.871 (1.690 to 2.094) | 1.818 (1.671 to 2.008) |
| popularity | 1.602 | 1.711 (1.505 to 1.935) | 1.771 (1.568 to 2.007) | 1.764 (1.579 to 1.998) |

All CIs cover the truth. Point estimates sit 6 to 10% above it in this single run, and DR gives the tightest intervals. The truth here (1.707) is higher than the on-policy RPT in the table above (1.248) because the OPE estimand ignores how the policy's own past offers change later eligibility (frequency caps, already-converted offers); that gap is a real limitation of treating checkouts as independent.

Open Bandit Dataset check, `PYTHONPATH=src python scripts/ope_obd.py` in a separate venv with `obp==0.4.1`: on the 10,000-row "men" sample with the random logging policy and a Bernoulli Thompson sampling target, our IPS, SNIPS and DR match obp's own estimators to 1e-6 (the script asserts it). The estimates (CTR 0.0045 for all three) have CIs of about 0.0024 to 0.0070 and just cover the target policy's logged CTR of 0.0069, so the sample is too small to say more. Data: Open Bandit Dataset, ZOZO, Inc., CC BY 4.0; obp is Apache-2.0.

### A/B harness

`ab_test` runs a Welch z-test on per-checkout revenue and reports the minimum detectable effect at the achieved sample size. Demo (popularity vs logistic, 20,000 checkouts per arm, disjoint random halves of the traffic): difference +0.218 RPT (95% CI +0.106 to +0.331), p = 0.0001, MDE 0.161. Per-checkout revenue has a standard deviation of 5.75 against a mean near 1.3, so detecting a 10% lift needs about 34,600 checkouts per arm.

### Performance

`make gate-perf`: open-loop load, 200 requests per second for 30 seconds against `POST /v1/decide` (default policy, Thompson sampling), single uvicorn worker, same machine as the load client: 6,000 of 6,000 succeeded, p50 2.35 ms, p95 3.57 ms, p99 6.79 ms, max 13.6 ms ([reports/load.json](reports/load.json)). The gate is p95 at most 50 ms.

## Quality gates

Wired in the [Makefile](Makefile) and [CI](.github/workflows/ci.yml): ruff and format, mypy (strict on `tme.core` and `tme.policies`), import-linter (`tme` must not import `tme_sim`), pytest with coverage of at least 85% (measured 94.8%), API contract tests plus a check that the exported OpenAPI file and generated TypeScript client are current, ESLint, Prettier, `tsc`, Vitest, Playwright end-to-end on desktop and mobile viewports, axe accessibility scans (zero critical or serious), the model-quality gate (logistic and Thompson sampling must beat random and popularity with non-overlapping 95% CIs on a fixed-seed 20k simulation, and logistic Brier at most 0.0245), the performance gate, and `docker compose build`. `make gates` passed locally on the commit that added them; the Playwright suite (11 tests) passed locally; I have not run the GitHub workflow itself.

## Limitations

- **Acceptance is simulated.** The hidden rule is my own design (a logistic model with interactions and per-shopper effects). Lifts measure learning in that world. They say nothing about real conversion rates, and the absolute accept rates (3 to 7%) are tuned, not observed.
- **Real data only supplies the shoppers.** Online Retail II is a UK gift-ware wholesaler. Verticals, devices, hours and baskets are mapped on top of it; the mapping is documented in the data card but is not ground truth.
- **The per-shopper layer shows no aggregate gain.** It makes the site visibly adapt for a person right after a click, and the ablation above found no measurable revenue change. I tuned it until it stopped hurting.
- **Popularity is hurt by the relevance floor** (18% show-nothing), which is partly an artifact of how I combine a popularity score with a floor, so it is a weaker baseline than a tuned one would be.
- **Thompson sampling needed tempering.** An untempered warm start jumped a context's P(accept) from 3.6% to 24% after one accept, so the update uses likelihood to the power 0.3, chosen on a small sweep on the same simulator. Treat the TS numbers as tuned.
- **The late-window RPT drop** visible in the learning curves affects all policies, including random; it comes from the calendar structure of the real data and was not investigated further.
- **OPE assumes independent checkouts.** Shopper state (caps, conversions) violates that, which is why OPE truth and on-policy RPT differ. The Open Bandit validation uses a small sample.
- **Single seeds.** Each table is one seed with bootstrap CIs over checkouts; there is no variation across seeds or across hidden-rule draws.
- **CI is unverified remotely**, and its fallback to synthetic data when the dataset download fails has not been run through the model gate.
- **Load numbers** come from one machine running client and server together, one worker, SQLite in WAL mode. Not a capacity claim.
- Payment fields are fake and labeled; do not enter real data.

## License and data

Code: no license file has been added yet; it is shared for learning use. Data: UCI Online Retail II, CC BY 4.0 (Chen, D., 2012, UCI Machine Learning Repository). Open Bandit Dataset sample: ZOZO, Inc., CC BY 4.0.
