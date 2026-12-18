# Transaction Moment Engine v2: Roadmap

Goal: turn v1 (one offer on the confirmation page) into an **end-to-end commerce-moment platform**. It should mirror, in simplified and fictional form, the product shape that transaction-moment companies describe publicly, and make every existing piece substantially better.

## What the public material describes (and what we mirror)

Public product pages from transaction-moment platforms (e.g. Rokt's site and docs; cite them in the README, vendor-stated) describe:

| Publicly described idea | What we build (fictional names, our own design) |
|---|---|
| One AI relevance engine powering every placement | One decision engine, one `/v1/decide` called per **placement** |
| In-cart upsell / cross-sell of relevant add-ons | **Cart Boost**: in-cart add-on suggestions (retailer's own and partner products) |
| Payment-page offers and incentives (e.g. "save on this order") | **Pay Perks**: a payment-page incentive that lowers the order total if accepted, with a guardrail against hurting checkout conversion |
| Confirmation-page offers, often a sequence | **Thank-You Offers**: the v1 confirmation offer, upgraded to an offer *sequence* with a session cap |
| Choosing to show nothing when it creates no value | Already in v1; now visible per placement, with a per-retailer CX floor |
| Choosing creative, placement and timing from real-time signals | Creative variants and layout (embedded vs overlay) chosen by the bandit |
| Suppressing repetitive and low-performing offers | Fatigue plus an auto-pause of offers below a quality score |
| Inputs: cart, order value, device, location, past interactions, partner attributes; first-party data not exposed to advertisers | A feature set extended with region and partner attributes; advertisers only see aggregates |
| Network effects: learning improves as more partners join | A **network toggle**: cross-retailer learning on vs siloed per retailer, with a measured difference |
| Advertisers pay for outcomes with closed-loop measurement | **Campaign Studio**: advertiser CPA bids, budgets, targeting, creatives, conversion reporting |
| Partner-configurable categories, campaign types, guardrails | **Partner Console**: retailer guardrails with live preview |
| One integration (SDK) powers the whole suite | **`tme.js` SDK**: one script tag drives all placements, demoed on a plain-HTML store too |

Rule: no real brand names, logos, styling or claims about any company's internals in the app. Fictional names only.

## A. New features

1. **Full-funnel placements.** Placements are cart → payment → confirmation → post-purchase "order status" page. Each is its own decision with shared session state, so the confirmation offer knows what Cart Boost showed. A funnel view shows the decision at each step.
2. **Offer sequencing.** After an accept or decline, a next offer can appear, up to N per session. The policy optimizes session value, not just the first slot.
3. **Pay Perks economics.** The incentive is funded by the advertiser and shown as a discount on the order. The simulator models a small chance that a payment-page offer distracts and causes abandonment. A checkout-conversion guardrail metric is shown, and the engine respects it.
4. **Campaign Studio (advertiser side).** Create a campaign: CPA bid, daily budget, pacing (even / ASAP), targeting (verticals, segments, devices, hours), 1–3 creative variants. Live reporting shows impressions, accepts, CPA, spend vs pacing curve and new vs returning customers acquired. New campaigns enter as cold-start offers.
5. **Partner Console (retailer side).** Per-retailer allowed categories, blocked advertisers, max offers per session, relevance floor, revenue share, and placements on/off. A side-by-side preview shows what a sample shopper would see. Revenue reporting is the retailer's share.
6. **Auction and ranking.** Rank by `P(accept) × bid × quality`, and show the margin split (advertiser pays → platform → retailer). A Sankey of the money flow goes on Insights.
7. **Creative and layout optimization.** The bandit chooses over (offer, creative, layout). The explainer shows which creative won and why.
8. **Network effects demo.** Toggle cross-retailer learning. Measure cold-start speed and RPT for a new retailer with network on vs off (multi-seed).
9. **Consent and privacy mode.** A shopper consent toggle: no consent = context-only features, no history. Measure and show the relevance cost. Advertisers only ever see aggregates.
10. **`tme.js` SDK.** A small, framework-free script exposing `TME.init({ retailerId })` and `TME.placement('confirmation', el, context)`. It renders offers, reports impressions and responses, and has a typed npm-style package in the repo. A plain `examples/static-store/` HTML page proves the single integration.
11. **Experiments page.** Configure an A/B (or A/B/n) between policies on crowd traffic, with sequential testing (always-valid p-values or mSPRT), guardrails (dismiss rate, checkout conversion) and a ship / don't-ship readout.
12. **Model upgrade.** Add a gradient-boosted model (scikit-learn `HistGradientBoostingClassifier` + isotonic calibration) to the policy registry. Compare it honestly with LR and linear Thompson sampling.

## B. Make the existing pieces much better

- **Design system and polish.**
  - Components: a consistent component library (Radix primitives + Tailwind, shadcn-style) and design tokens.
  - Look: dark mode and modern typography (Inter or Geist).
  - Motion: Framer Motion transitions, plus skeleton and empty states.
  - Product feel: the storefronts should feel like real modern shops.
  - Mobile-first: offer card, bottom sheets and touch targets.
- **The Pay moment.** Animate the processing state with a live latency-budget bar: eligibility → features → scoring → selection, each stage's real ms from server timings. This makes the "milliseconds matter" point visible.
- **Why this offer?**
  - Chart: a waterfall of logit contributions.
  - Thompson sampling: a mini posterior plot (mean ± uncertainty and the sampled value) for the top candidates.
  - Inline "what if": change the hour, device or consent and see the ranking reflow instantly (dry-run decide, no logging).
- **Watch it learn.** An animated before/after of the posterior and the shopper affinity. A "next 5 orders" forecast shows how the offer mix will likely shift.
- **Journey.** A rich timeline across all placements and retailers, with filters, an affinity radar per tag and a network-learning annotation ("learned at Stagepass, used at Farway").
- **Insights becomes an operator dashboard.**
  - Filters: time window and cohort filters (device, vertical, new/returning, placement).
  - Visuals: a funnel by placement, a revenue Sankey, the offer mix and an explore-share chart.
  - Policy table: multi-seed CIs.
  - Live updates: SSE with backpressure.
- **Backend quality.**
  - Requests: idempotent `/feedback` (idempotency key) and request validation everywhere.
  - Observability: structured JSON logs, per-stage timing returned in the response and exported as Prometheus metrics, and OpenTelemetry tracing spans per decision stage (console exporter, no vendor).
  - Configuration: config hot-reload for retailer guardrails and campaigns.
- **Measurement rigor.**
  - Seeds: every reported table runs over 5 seeds (mean ± CI across seeds).
  - Tuning: tuned parameters come from a separate tuning seed set.
  - Results: `docs/RESULTS.md` is regenerated by one command.
- **Testing.**
  - Unit tests: property-based tests (Hypothesis) for eligibility, caps, budget pacing and auction ranking.
  - SDK and new pages: SDK unit tests and Playwright e2e for every placement, Campaign Studio, Partner Console and Experiments.
  - Visual checks: visual regression snapshots for key screens.
- **CI on GitHub.** The repo now exists: make the workflow actually run green on GitHub, cache dependencies, and upload Playwright traces and reports as artifacts.

## C. Phases (commit after each; every phase keeps `make gates` green)

1. Design system + Pay-moment latency bar + explainer/learn upgrades (pure UX improvement of v1).
2. Placements API + Cart Boost + Pay Perks + offer sequencing + funnel simulator (abandonment model).
3. Campaign Studio + Partner Console + auction/money flow + config hot-reload.
4. Creative/layout optimization + gradient-boosted model + consent mode + network toggle.
5. `tme.js` SDK + static-store example.
6. Experiments page with sequential testing + multi-seed measurement + regenerated RESULTS.md.
7. Observability, idempotency, property tests, visual regression, GitHub CI green.
8. Robustness (section D): resilience, chaos, integrity, model safety, hardening, ops, soak, runbook.
9. README refresh: new screenshots/GIF, updated architecture diagram, cited public sources for the industry context, measured numbers only.

## D. Robustness (every item needs a test or a measured check)

Folded into the phase where it fits; whatever is left lands in phase 8.

| # | Item | Proof | Phase |
|---|---|---|---|
| 1a | Checkout never breaks: hard client timeout, async load, React error boundaries; SDK renders nothing if `/decide` is slow, errors or is unreachable, and the order still completes | Playwright with a blocked/slow API; SDK unit tests | 5 (SDK), 8 |
| 1b | Server: per-stage timeouts, circuit breaker around scoring, degrade path current policy, LR, popularity, nothing; decision records the tier that answered | unit and integration tests; tier logged in `decisions` | 4 |
| 2 | Chaos: model latency, model exception, corrupt or missing model file, DB locked or unavailable, SSE drop; checkout completes, p95 within budget, fallback tier logged; `make chaos` | `backend/tests/chaos`, results in RUNBOOK | 8 |
| 3 | Integrity: WAL, explicit transactions, versioned migrations; atomic budget spend (50 parallel accepts, no overspend); feedback idempotency and validation (unknown decision, offer not shown, double accept, attribution window); late and out-of-order feedback; thread-safe model updates | concurrency tests | 4 and 7 |
| 4 | Model safety: clip probabilities, NaN guards; schema version + checksum on artifacts; checkpoint and restore of bandit state; PSI and calibration drift panel with thresholds | tests; Insights panel e2e | 4 and 7 |
| 5 | Hardening: strict validation, payload limits, per-shopper and per-IP rate limits, locked CORS, security headers, bot-burst filter, schemathesis fuzzing in CI | tests; CI job | 7 |
| 6 | Ops: pydantic YAML validation with clear startup errors; liveness vs readiness; graceful shutdown; non-root pinned Docker with healthcheck; pip-audit, npm audit, secret scan, OpenAPI drift check; Dependabot | CI; tests | 7 |
| 7 | Frontend resilience: retry with backoff, SSE reconnect with visible state, offline and slow states, no layout shift when an offer arrives late | Playwright with throttling and offline API | 8 |
| 8 | 10-minute soak (memory and latency stable); determinism (same seed, identical results) | scripts and tests; numbers in RUNBOOK | 8 |
| 9 | `docs/RUNBOOK.md`: SLOs, failure-modes table, measured chaos and soak results | document | 8 |

## Done means
- A shopper can go cart → payment → confirmation → order status at any store and see a decision at each placement.
- An advertiser can launch a campaign and a retailer can change a guardrail; both visibly change what shoppers see.
- The SDK works on the static store.
- All gates are green locally and on GitHub Actions.
- Every number in RESULTS.md comes from the regenerate command (5 seeds).
- Checkout completes under every injected failure in section D, with the fallback tier logged.
