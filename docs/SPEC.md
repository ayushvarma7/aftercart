# Transaction Moment Engine: Project Spec

A real-time, post-purchase offer platform with a working checkout website.
This file is the source of truth for scope. `docs/PROPOSAL.md` turns it into a concrete design.

## 0. Disclaimer (README and website footer)

This is an independent learning project. It is inspired by the publicly described
"Transaction Moment" model of e-commerce offers (popularized by companies such as Rokt).
It is a simplified simulation and is not affiliated with or endorsed by any company.
It uses no proprietary data, code, branding or internal details. All retailers,
advertisers and offers are fictional. Any fact about real companies in the README must
cite a public source.

## 1. Background: why the Transaction Moment matters

When a shopper clicks "Pay", there is a short window before the confirmation page loads.
Intent and trust are at their peak. Historically this page earned nothing. A
transaction-moment platform uses it to show ONE highly relevant extra offer.

Three-sided marketplace:
- **Retailer**: earns a revenue share; wants relevance, because a bad offer damages its brand at the worst moment.
- **Advertiser**: pays per accepted offer (CPA); gets a customer who is actively buying.
- **Shopper**: gets one useful offer instead of generic ads; ignoring or dismissing it has a cost to the system.

Hard parts: speed (milliseconds), relevance (expected value, not just clicks), learning
under partial feedback (you only see the outcome of the offer you showed, so you must
explore), and measurement (proving each change is better).

## 2. Problem statement

Given a completed purchase (context x) and the eligible offers A(x), choose at most one offer:

```
a* = argmax_{a in A(x)}  P(accept | x, a, shopper history) * payout(a)
subject to:
  - P(accept) >= relevance_floor; "show nothing" is a valid action
  - eligibility: retailer exclusions / competitor blocks, advertiser budget + pacing,
    per-shopper frequency caps
  - p95 decision latency < 50 ms, with a fallback if scoring times out
```

- **DECIDE**: score and select in real time.
- **LEARN**: update from every accept / ignore / dismiss, both globally and per shopper, while exploring a controlled share of traffic.
- **TARGET**: personalize with first-party signals only (this order, past orders, past offer responses, time, device, segment).

## 3. Data strategy: real context + synthetic outcomes

### 3.1 Real purchase context
- **Olist Brazilian E-Commerce** (CC BY-NC-SA 4.0), or **UCI Online Retail II** (CC BY 4.0).
- Used for: the storefront product catalog and prices, background "crowd" traffic, and repeat-shopper histories.
- Map categories to 5 fictional verticals: ticketing/events, apparel, travel, electronics, food/grocery.
- Device and segment are synthetic where the data lacks them.

### 3.2 Synthetic offer catalog (fictional)
- ~8 advertisers, ~15–20 offers, each with a CPA payout, daily budget, eligible verticals, tags, a premium flag and a creative.
- Payout split: retailer share / platform share, shown in the UI.

### 3.3 Hidden ground-truth acceptance model (simulated shoppers only)
- A secret logistic function with interactions (ticketing+evening+mobile → parking; high basket → premium; travel+weekend → insurance; new → trials; fatigue decay; already-converted → near zero, related offers up).
- Per-shopper random effects plus noise; seedable; versioned rule_v1 / rule_v2 (drift).
- An isolated module the service cannot import (a test enforces it).
- Real website clicks are real feedback. The hidden rule only drives the simulated crowd.

### 3.4 Off-policy evaluation validation
- Open Bandit Dataset + Open Bandit Pipeline (verify the license), used to validate the IPS / SNIPS / DR estimators.

## 4. The website (centerpiece)

Polished, responsive, original design, with no real brand styling. Fictional stores:
**Stagepass** (tickets), **Threadline** (apparel), **Farway** (travel), **Voltcart** (electronics), **Pantry Now** (food).

1. **Storefront & checkout**: store → products → cart → checkout (fake, labeled payment fields) → Pay → processing → confirmation page with a native offer card. Actions: Accept / No thanks / Not relevant. Optional second offer (feature flag).
2. **Shopper identity & targeting**: shopper switcher (new vs returning, personas with histories from real data); everything saved to history; the targeting signals in use are shown; privacy note; "reset my data".
3. **Context controls**: real local clock by default plus a time-travel slider (hour, weekday); device toggle; policy selector (random, popularity, LR, ε-greedy, Thompson sampling).
4. **"Why this offer?" explainer**: every candidate with eligibility/filter reason, P(accept) ± uncertainty, payout, EV, relevance-floor result, explore/exploit, top feature contributions, latency, model version.
5. **"Watch it learn"**: before/after diff after each response (per-shopper affinity, global posterior, next-order ranking); shopper journey timeline; replay.
6. **Simulated crowd**: run N background shoppers; drift toggle; cold-start new offer.
7. **Insights page** (live via SSE/WebSocket): acceptance rate, RPT, revenue split, offer mix, explore share, dismiss rate, p50/p95/p99 latency, policy comparison with CIs, learning curves + regret, segment breakdowns, cold-start and drift charts, OPE panel.

## 5. Backend components

- **A) Data pipeline**: download scripts, cleaning, vertical mapping, catalog, crowd contexts, offer catalog, hidden rule, data card.
- **B) Decision service (FastAPI)**: `/decide`, `/feedback`, shopper/order/catalog/offer endpoints, simulation endpoints, metrics stream, `/health`. Pipeline: eligibility → in-memory features → scoring → constraints → selection → logging, with a timeout fallback. Logs decisions with propensities to SQLite.
- **C) Models & policies**: random, popularity, logistic regression (AUC, log loss, Brier, reliability), ε-greedy, linear Thompson sampling, a discounted variant, a cold-start prior, a per-shopper affinity/fatigue layer. Selection = argmax EV with floor and "show nothing".
- **D) Simulator & measurement**: identical replayed traffic, business and guardrail metrics, learning curves, regret, segments, OPE, A/B harness with CIs and MDE, load test.

## 6. Extensibility
Policy interface (`score` / `update`) registered by config; a pluggable eligibility rule chain; a data source adapter; retailers and offers in config files; feature flags; OpenAPI → generated TypeScript client.

## 7. Quality gates (CI must be green)
- GitHub Actions: lint, type check, unit, integration, e2e, build, Docker build.
- Python: ruff + mypy (strict on core), pytest coverage ≥ 85% on core.
- Frontend: ESLint + TS strict, Vitest + Testing Library, Playwright e2e of the full flow.
- Required tests: data schema + seed reproducibility + license metadata; eligibility/budget/pacing/caps/exclusions; scoring/EV/floor/show-nothing; bandit update/decaying ε/cold-start prior; per-shopper affinity + fatigue; propensities; OPE on toy cases; timeout fallback; hidden-rule isolation; API contract.
- Performance gate: p95 `/decide` ≤ 50 ms at the stated RPS.
- Model quality gate: fixed-seed sim, LR and TS beat both baselines on RPT with non-overlapping CIs; Brier under a threshold.
- Accessibility gate: axe in Playwright, keyboard-navigable checkout.
- Pre-commit hooks.

## 8. Build order
1. Data pipeline, catalog, hidden rule, data card; baselines measured.
2. Logistic regression + calibration.
3. Decision service + API contract.
4. Simulator + measurement.
5. Bandits, per-shopper layer, learning curves, regret.
6. Website: storefront → checkout → offer → feedback.
7. Website: shopper switcher, context controls, explainer, watch-it-learn, journey.
8. Crowd, drift, cold start; insights page with live streams.
9. OPE (validated on Open Bandit) + A/B harness.
10. Quality gates + CI end to end; load test.
11. README: Mermaid architecture, how to run, screenshots/GIF, results, limitations.

## 9. Success criteria (measured numbers only; never invent them)
Lift table with CIs across all policies; learning curve + regret; website demonstrates that offers change by time/device/segment/history and that feedback visibly changes scores; cold-start impressions to correct rank; drift recovery time; p50/p95/p99 latency at a stated RPS and hardware; all CI gates green.

## 10. Tech
Backend: Python 3.11, FastAPI, uvicorn, pandas, numpy, scikit-learn, SQLite, pytest, ruff, mypy.
Frontend: React + TypeScript + Vite, Tailwind, Recharts, TanStack Query, Vitest, Playwright.
Infra: Docker + docker-compose, Makefile, GitHub Actions. Optional: obp, locust.

## 11. Rules
- Public data only through download scripts; never commit raw data; respect licenses.
- No real brands, logos or styling. Fake, labeled payment fields; never collect real payment or personal data.
- Every README metric comes from a reproducible run (command, seed, commit).
- Hidden rule isolated. Synthetic/hashed shopper IDs. Honest limitations section.
