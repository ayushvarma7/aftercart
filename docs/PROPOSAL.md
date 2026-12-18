# Transaction Moment Engine: Design Proposal

Status: **proposed**. It implements `docs/SPEC.md`. Any section can change before code is written.

---

## 1. Architecture

```mermaid
flowchart LR
  subgraph Web["Web app (React + Vite)"]
    SF[Storefronts & checkout] --> CONF[Confirmation page + offer card]
    CONF --> EXP["Why this offer?"]
    CONF --> LEARN["Watch it learn" / journey]
    CTRL[Context controls: clock, device, policy, shopper]
    INS[Insights page]
  end

  subgraph API["Decision service (FastAPI)"]
    DEC["/decide"] --> ELIG[Eligibility chain]
    ELIG --> FEAT[Feature builder, in-memory]
    FEAT --> POL[Policy registry: random, popularity, LR, eps-greedy, LinTS]
    POL --> PERS[Per-shopper layer: affinity, fatigue]
    PERS --> SEL[EV selection + relevance floor + show-nothing]
    SEL --> LOG[(SQLite: decisions, feedback)]
    FB["/feedback"] --> POL
    FB --> PERS
    FB --> LOG
    STREAM["/stream/metrics (SSE)"]
  end

  subgraph Sim["Simulator (separate package)"]
    CROWD[Crowd runner] -->|HTTP or in-process| DEC
    RULE[[Hidden rule v1/v2]] --> CROWD
    CROWD --> FB
  end

  subgraph Data["Data pipeline"]
    RAW[UCI Online Retail II] --> PREP[Clean + map] --> PQ[(Parquet: shoppers, contexts)]
    CFG[YAML: retailers, offers, advertisers]
  end

  Web <-->|typed client from OpenAPI| API
  PQ --> API
  PQ --> Sim
  CFG --> API
  LOG --> MEAS[Measurement: metrics, OPE, A/B, reports] --> INS
```

Key boundary: `sim/hidden_rule.py` lives in the `tme_sim` package. The service package `tme` must never import `tme_sim`, and an import-linter test enforces this.

---

## 2. Repository structure

```
transaction-moment-engine/
├── README.md
├── Makefile                      # setup, data, train, serve, web, sim, test, gates, load
├── docker-compose.yml            # api + web (+ optional postgres)
├── .github/workflows/ci.yml
├── .pre-commit-config.yaml
├── docs/
│   ├── SPEC.md
│   ├── PROPOSAL.md
│   └── DATA_CARD.md
├── config/
│   ├── retailers.yaml            # 5 fictional stores, theme tokens, exclusions
│   ├── advertisers.yaml          # 8 fictional advertisers, budgets
│   ├── offers.yaml               # 18 offers, payout, tags, creative
│   ├── policies.yaml             # registered policies + hyperparams
│   └── flags.yaml                # offer_sequence, per_shopper_layer, explainer_detail
├── backend/
│   ├── pyproject.toml            # ruff, mypy, pytest, coverage config
│   ├── src/tme/                  # SERVICE package (never imports tme_sim)
│   │   ├── api/                  # FastAPI app, routers, schemas (pydantic)
│   │   │   ├── app.py
│   │   │   ├── routes_decide.py
│   │   │   ├── routes_shoppers.py
│   │   │   ├── routes_catalog.py
│   │   │   ├── routes_sim.py     # thin proxy to the simulator control interface
│   │   │   └── routes_metrics.py # SSE stream
│   │   ├── core/
│   │   │   ├── context.py        # DecisionContext dataclass
│   │   │   ├── features.py       # feature vector for (context, offer)
│   │   │   ├── eligibility/      # rule chain: base.py + one file per rule
│   │   │   ├── selection.py      # EV, floor, show-nothing, propensity
│   │   │   ├── personalization.py# per-shopper affinity + fatigue
│   │   │   └── explain.py        # feature contributions, candidate table
│   │   ├── policies/
│   │   │   ├── base.py           # Policy protocol: score(), update(), propensities()
│   │   │   ├── registry.py
│   │   │   ├── random_policy.py
│   │   │   ├── popularity.py
│   │   │   ├── logistic.py
│   │   │   ├── epsilon_greedy.py
│   │   │   └── lin_ts.py         # linear Thompson sampling (+ discount factor)
│   │   ├── storage/              # SQLite repo layer (SQLAlchemy Core), migrations
│   │   ├── measurement/          # metrics, CIs, OPE (ips, snips, dr), ab.py
│   │   └── config.py
│   ├── src/tme_data/             # data pipeline (download, clean, map, data card)
│   ├── src/tme_sim/              # hidden rule, crowd runner, drift, cold start
│   ├── scripts/                  # train_lr.py, run_comparison.py, validate_ope_obd.py
│   └── tests/
│       ├── unit/ integration/ contract/
│       ├── gates/                # model-quality gate, perf gate
│       └── test_import_boundary.py
├── web/
│   ├── package.json  vite.config.ts  tailwind.config.ts  tsconfig.json
│   ├── src/
│   │   ├── api/                  # generated client (openapi-typescript) + query hooks
│   │   ├── stores/               # one theme per retailer (tokens from retailers.yaml)
│   │   ├── pages/                # Home, Store, Cart, Checkout, Confirmation, Journey, Insights
│   │   ├── components/
│   │   │   ├── offer/            # OfferCard, OfferSequence
│   │   │   ├── explain/          # CandidateTable, ContributionBars, LearnDiff
│   │   │   ├── controls/         # ShopperSwitcher, ClockControl, DeviceToggle, PolicySelect
│   │   │   └── charts/
│   │   └── lib/
│   └── tests/ (vitest) + e2e/ (playwright, axe)
├── load/                         # locust file + async client
└── reports/                      # generated: results.md, charts/*.png (git-tracked outputs)
```

---

## 3. Data plan

| Source | Role | License | Access |
|---|---|---|---|
| **UCI Online Retail II** (primary) | Real shopper behavior: customer IDs, repeat frequency, basket value distribution, timestamps | CC BY 4.0 | Direct download from the UCI archive, no login |
| Olist Brazilian E-Commerce (optional adapter) | Alternative context source with product categories | CC BY-NC-SA 4.0 | Kaggle API (needs the user's own Kaggle token) |
| Open Bandit Dataset (small sample, via `obp`) | Validate the OPE estimators on real logged bandit data | Check at download (CC BY 4.0 per release notes) | `obp` bundles a 10k-row sample |

**Why UCI as primary:** a permissive license and a scriptable download with no credentials. It has real customer IDs, which gives honest new-vs-returning and repeat patterns.

**What's real vs synthetic (shown in DATA_CARD.md):**
- *Real*: the shopper population (from customer IDs), each shopper's purchase cadence and order count, basket-value distribution (rescaled per vertical), and calendar patterns (weekday).
- *Synthetic*: vertical assignment (each shopper gets a vertical affinity mix), product items per store (fictional catalog, prices drawn from the real basket distribution rescaled to vertical ranges), device, segment, and hour of day. UCI hours are UK business hours, so hours are resampled from vertical-specific profiles. This is a known bias, documented.
- *Hidden*: acceptance outcomes for crowd traffic.

**Pipeline outputs** (`data/processed/`, gitignored, regenerated by `make data`):
- `shoppers.parquet`, `crowd_contexts.parquet` (~100k rows), `catalog_<store>.parquet`, and `data_manifest.json` (source URL, sha256, license, row counts, seed).

---

## 4. Data schema (SQLite)

```sql
shoppers(
  shopper_id TEXT PK,            -- synthetic, e.g. "shp_9f2c…" (hash of source id + salt)
  persona TEXT,                  -- student | family | business_traveler | concertgoer | bargain_hunter | null
  segment TEXT,                  -- new | returning (derived from order count)
  is_demo_user BOOLEAN,          -- true for website shoppers, false for crowd
  created_at TIMESTAMP
)

orders(
  order_id TEXT PK, shopper_id TEXT FK,
  retailer_id TEXT,              -- stagepass | threadline | farway | voltcart | pantrynow
  vertical TEXT, basket_value REAL, n_items INT,
  item_categories TEXT,          -- JSON array
  device TEXT,                   -- mobile | desktop | tablet
  local_hour INT, weekday INT,   -- effective values (may come from time-travel)
  is_time_travel BOOLEAN,
  created_at TIMESTAMP
)

offers(                          -- loaded from offers.yaml, plus runtime-launched cold-start offers
  offer_id TEXT PK, advertiser_id TEXT, title TEXT, category TEXT,
  tags TEXT, payout REAL, retailer_share REAL, premium BOOLEAN,
  eligible_verticals TEXT, launched_at TIMESTAMP, active BOOLEAN
)

advertiser_budget(advertiser_id TEXT, day DATE, budget REAL, spent REAL, PRIMARY KEY(advertiser_id, day))

decisions(
  decision_id TEXT PK, order_id TEXT FK, shopper_id TEXT,
  policy TEXT, policy_version TEXT,
  chosen_offer_id TEXT NULL,     -- NULL = show nothing
  p_accept REAL, p_std REAL, expected_value REAL,
  propensity REAL,               -- P(policy picks chosen action | context); required for OPE
  explore BOOLEAN, fallback_used BOOLEAN,
  candidates TEXT,               -- JSON: [{offer_id, eligible, filter_reason, p, std, ev, passes_floor}]
  latency_ms REAL, source TEXT,  -- web | crowd
  rule_version TEXT NULL,        -- crowd only
  created_at TIMESTAMP
)

feedback(
  decision_id TEXT PK FK, outcome TEXT,  -- accept | ignore | dismiss
  reward REAL,                   -- payout if accept else 0
  created_at TIMESTAMP
)

exposures(shopper_id TEXT, offer_id TEXT, shown_at TIMESTAMP)        -- frequency caps / fatigue
shopper_affinity(shopper_id TEXT, key TEXT, value REAL, PRIMARY KEY(shopper_id, key))
  -- key = "offer:<id>" or "tag:<tag>", updated on feedback

model_state(policy TEXT PK, version TEXT, blob BLOB, n_updates INT, updated_at TIMESTAMP)
```

**Feature vector** for (context, offer): one-hot vertical, device, hour bucket (morning/afternoon/evening/night), weekend, segment, persona, log basket value, offer category/tags, premium; crossed features vertical×offer_category, hour_bucket×offer_category, device×offer_category, price_band×premium; plus shopper features: exposures of this offer (7d), prior accept of a sibling tag, and orders in the same vertical.

---

## 5. API contract (v1)

| Method | Path | Purpose |
|---|---|---|
| POST | `/v1/decide` | Pick an offer for an order |
| POST | `/v1/feedback` | Record accept / ignore / dismiss and return the learning diff |
| GET  | `/v1/stores`, `/v1/stores/{id}/products` | Storefront catalog |
| GET/POST | `/v1/shoppers`, `/v1/shoppers/{id}` | Personas, create demo shopper |
| GET  | `/v1/shoppers/{id}/journey` | Orders + offers + responses timeline |
| DELETE | `/v1/shoppers/{id}/data` | Reset my data |
| GET  | `/v1/offers` | Offer catalog + live stats |
| POST | `/v1/sim/crowd` | `{n, policy, rule_version}`; runs in the background, returns a job id |
| POST | `/v1/sim/drift` | Switch the active rule version |
| POST | `/v1/sim/cold-start` | Launch a new offer from a template |
| GET  | `/v1/metrics/summary?window=` | Snapshot for the insights page |
| GET  | `/v1/metrics/stream` | SSE: metrics ticks every 1 s |
| GET  | `/v1/health` | Liveness + model versions |

**`POST /v1/decide` request**
```json
{
  "shopper_id": "shp_9f2c",
  "retailer_id": "stagepass",
  "items": [{"product_id": "sp_204", "category": "concert", "price": 89.0, "qty": 2}],
  "device": "mobile",
  "client_time": {"local_hour": 20, "weekday": 4, "time_travel": false},
  "policy": "lin_ts"
}
```

**Response**
```json
{
  "decision_id": "dec_…", "order_id": "ord_…",
  "offer": {"offer_id": "park_city", "title": "Reserve parking near the venue",
            "body": "…", "cta": "Add parking · $15", "advertiser": "ParkRight (fictional)"},
  "p_accept": 0.142, "p_std": 0.031, "expected_value": 1.70,
  "propensity": 0.91, "explore": false, "fallback_used": false,
  "policy": "lin_ts", "policy_version": "lin_ts@2026-12-18T10:02:11Z#4211",
  "latency_ms": 6.4,
  "explanation": {
    "candidates": [
      {"offer_id": "park_city", "eligible": true, "p": 0.142, "std": 0.031, "ev": 1.70, "passes_floor": true, "rank": 1},
      {"offer_id": "ride_credit", "eligible": true, "p": 0.090, "std": 0.044, "ev": 0.90, "passes_floor": true, "rank": 2},
      {"offer_id": "travel_ins", "eligible": false, "filter_reason": "retailer_exclusion"}
    ],
    "contributions": [{"feature": "vertical=ticketing × parking", "value": 0.61},
                      {"feature": "hour=evening × parking", "value": 0.34},
                      {"feature": "exposures_7d=2", "value": -0.22}],
    "signals_used": ["current order", "evening", "mobile", "returning shopper", "2 prior concert orders"]
  }
}
```
`offer` is `null` when nothing clears the floor; the explanation still lists the candidates.

**`POST /v1/feedback`** `{decision_id, outcome}` → `{recorded: true, diff: {offer_id, shopper: {before, after}, global: {mean_before, mean_after, std_before, std_after}, next_ranking_preview: [...]}}`

The OpenAPI schema is generated by FastAPI and exported to `web/src/api/schema.ts` with `openapi-typescript`. Contract tests check example payloads against the schema.

---

## 6. Fictional world

**Stores**
| id | Name | Vertical | Example products | Excludes |
|---|---|---|---|---|
| stagepass | Stagepass | ticketing/events | concerts, sports, theatre | competitor ticketing offers |
| threadline | Threadline | apparel | sneakers, jackets | other apparel |
| farway | Farway | travel | flights, hotels | other travel booking |
| voltcart | Voltcart | electronics | laptops, headphones | other electronics retail |
| pantrynow | Pantry Now | food/grocery | weekly basket, snacks | competing grocery delivery |

**Advertisers (8, fictional):** ParkRight (parking), Zoomly Rides (rideshare), DishDash (food delivery), StreamBox (streaming), SafeTrip (travel insurance), CareShield (warranties), FitPass (gym), GiveRound (charity).

**Offers (18):** e.g. venue parking, airport parking, ride credit, airport transfer, delivery trial $10, delivery trial free-week, streaming 30-day trial, music streaming trial, trip insurance basic/premium, device warranty 2y/3y, gym 7-day pass, charity round-up, meal-kit trial, audiobook trial, travel eSIM, sneaker-care kit. Each has a payout ($2–$40), retailer share (30–50%), tags and a daily budget.

**Hidden rule v1** (in `tme_sim`): logit = base(offer) + Σ interaction weights + shopper random effect + fatigue(−0.5 × exposures_7d) − 4 × already_converted + N(0, σ). Base rates are set so the crowd's average acceptance is a few percent (an assumption, stated in the data card).
**Rule v2** (drift): parking demand collapses (−1.5), DishDash free-week becomes hot in evenings (+1.2), and the premium effect is halved.

---

## 7. Text wireframes

**Home**
```
[TME logo]  Stores  Journey  Insights                 [Shopper: Ayush · returning ▾] [🕗 20:14 Fri ⟲] [📱 Mobile ▾] [Policy: Thompson ▾]
──────────────────────────────────────────────────────────────────────────────────────
  "Every checkout is a moment."  short explainer of the Transaction Moment + 3-sided value
  [Stagepass] [Threadline] [Farway] [Voltcart] [Pantry Now]     ← store tiles in their own themes
  Live strip: 1,284 decisions today · accept 4.1% · RPT $612 · p95 7 ms
```

**Store → Cart → Checkout** (themed per store)
```
Product grid (price, category) → [Add] → Cart drawer (items, total)
Checkout: Name / Address / Card — prefilled DEMO values, labeled "Demo only, nothing is charged"
                                           [ Pay $178.00 ]
```

**Processing → Confirmation (the Transaction Moment)**
```
✓ Order confirmed · Stagepass · 2 × Arena Night Tour · $178.00
┌───────────────────────────── Offer (native card) ─────────────────────────────┐
│ 🅿  Reserve parking near the venue        from ParkRight (fictional)          │
│ Skip the queue on show night. $15, cancel anytime.                             │
│ [ Yes, add parking ]   [ No thanks ]   Not relevant                            │
└────────────────────────────────────────────────────────────────────────────────┘
▸ Why this offer?  (expand)
   Signals: current order · evening · mobile · returning · 2 prior concert orders
   ┌ offer ─────────── elig ─ P(accept) ── payout ── EV ─── floor ┐
   │ Venue parking     ✓      14.2% ±3.1   $12      $1.70  ✓  ★ │
   │ Ride credit       ✓       9.0% ±4.4   $10      $0.90  ✓    │
   │ Streaming trial   ✓       2.1% ±1.0   $25      $0.53  ✓    │
   │ Trip insurance    ✗ retailer exclusion                      │
   │ Gym pass          ✗ frequency cap (3 in 7d)                 │
   └──────────────────────────────────────────────────────────────┘
   Contribution bars: +ticketing×parking  +evening×parking  −shown twice this week
   exploit · Thompson sampling v#4211 · 6.4 ms
```

**After clicking (Watch it learn)**
```
You accepted Venue parking.
  For you:     parking affinity 0.00 → +0.40 · this offer now capped (already converted)
  Everyone:    P(accept | ticketing, evening, mobile) 14.2% → 14.6%  · uncertainty ±3.1 → ±2.9
  Next order preview: 1) Ride credit ↑  2) Delivery trial  3) Streaming trial
[ Place the same order again ]   [ Change the time to 09:00 and replay ]
```

**Journey**
```
Timeline (newest first): order card → offer shown → response badge (accepted / ignored / not relevant)
Side chart: offer mix shown to this shopper over time; affinity bars per tag
```

**Insights**
```
KPI tiles: Accept rate · RPT · Retailer revenue · Platform revenue · Dismiss rate · p95 latency
Charts: RPT learning curve by policy · cumulative regret · offer mix (stacked area) · explore share
Tables: policy comparison (acceptance, RPT, lift vs random, 95% CI) · segment breakdown (device, vertical, new/returning, hour)
Controls: [Run 1,000 crowd shoppers ▾ policy] [Switch to rule v2 (drift)] [Launch new offer (cold start)]
Panels: cold-start rank-over-impressions · drift recovery · OPE estimate vs truth
```

---

## 8. Quality gates (how each is enforced)

| Gate | Tool | Threshold | Where |
|---|---|---|---|
| Lint / format | ruff, ESLint, Prettier | 0 errors | pre-commit + CI |
| Types | mypy (strict on `tme.core`, `tme.policies`), `tsc --noEmit` strict | 0 errors | CI |
| Unit + integration | pytest, vitest | all pass; coverage ≥ 85% on core | CI |
| Import boundary | test + import-linter | `tme` ↛ `tme_sim` | CI |
| API contract | schemathesis-lite or pydantic example validation | all examples valid | CI |
| E2E | Playwright | full flow passes on chromium (desktop + mobile viewport) | CI |
| Accessibility | @axe-core/playwright | 0 critical/serious | CI |
| Performance | async load client, 200 RPS × 30 s | p95 `/decide` ≤ 50 ms | CI (`make gate-perf`) |
| Model quality | fixed-seed 20k crowd sim | LR and LinTS RPT > random and popularity, non-overlapping 95% CIs; LR Brier ≤ threshold set after the first measured run | CI (`make gate-model`) |
| Docker | `docker compose build` | succeeds | CI |

---

## 9. Decisions you may want to change
1. **UCI Online Retail II as primary data** (vs Olist, which needs Kaggle credentials).
2. **SQLite only**, with Postgres left as an optional compose profile (not built in v1).
3. **SSE rather than WebSockets** for live metrics (simpler, one-way is enough).
4. **Bandits hold their state in memory** and checkpoint to `model_state` every N updates.
5. **Offer sequence** (a second offer after accept) behind a flag and off by default.
