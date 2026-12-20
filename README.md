# Aftercart

A working, end-to-end version of a **post-purchase offer platform**: the moment after a shopper clicks "Pay", the system picks the one extra offer most likely to be useful (a free trial, parking near the venue, trip cover), learns from whether the shopper accepts, explains its choice, and never gets in the way of checkout.


<p align="center">
  <a href="https://youtu.be/3mPqLwP2Zt8"><img src="docs/img/video-thumb.png" alt="Watch the Aftercart walkthrough video" width="100%"></a>
</p>

<p align="center">
  <a href="https://youtu.be/3mPqLwP2Zt8"><img src="https://img.shields.io/badge/%E2%96%B6%20Watch%20the%20walkthrough-5b0e9e?style=for-the-badge" alt="Watch the walkthrough"></a>
</p>

## The idea

Right after paying, a shopper's attention and trust are at their peak. A platform can use that moment to show a relevant offer, and everyone gains if it is the right one:

- **Shopper**: sees one useful thing instead of generic ads.
- **Retailer**: earns a revenue share, so wants relevance, not spam, and can cap how much it is allowed to disturb checkout.
- **Advertiser**: pays only when the shopper accepts, within a daily budget.

Choosing in milliseconds is a learning problem. For every placement the engine filters what is not allowed, scores the rest with a model, picks by expected revenue (probability x payout x quality), reserves the advertiser's budget, and updates itself from the shopper's answer.

## What is in it

| Area | What you can do |
|---|---|
| **Checkout placements** | Offers at four moments: Cart Boost (add-on in the cart), Pay Perk (discount at payment), the confirmation page (with a follow-up offer after an accept) and the order status page. One session shares caps and avoids repeats. |
| **Realistic checkout** | Cart page and drawer (steppers, undo, saved for later, promo codes, free-shipping bar), then contact, address, delivery and payment steps with a live order summary, card validation, demo decline and verification outcomes, a receipt preview, delivery timeline and order tracking. Ticket, travel and food stores add seats, trip dates and delivery slots. All values are fake; nothing is charged. |
| **Explain and learn** | "Why this offer?" lists every candidate, filters and score contributions. "Watch it learn" shows how one answer moved the model. A latency bar shows real per-stage timings. |
| **Models** | Popularity, logistic regression, gradient boosting, epsilon-greedy and Thompson sampling. Creative and layout variants are chosen per device by a bandit. Privacy mode ("contextual") uses no shopper history. |
| **Campaign Studio** | Advertisers create offers with a bid and daily budget. Ranking uses bid x probability x quality. Hold-and-settle budgets never overspend. |
| **Partner Console** | Retailers pick placements, caps and a maximum abandonment rate, see revenue and a money-flow diagram. |
| **Experiments** | Paired A/B tests on identical shoppers with an always-valid sequential test (mSPRT), a confidence sequence, guardrails and a ship / do not ship verdict. |
| **Model health** | Score drift (PSI) and live calibration on the Insights page, with alert levels. |
| **SDK** | `tme.js`, a drop-in script for any plain HTML store ([example](examples/static-store)). It renders nothing if the API is slow or down. |
| **Reliability** | Tiered fallback (model, logistic, popularity, nothing), circuit breaker, deferred log writes during database faults, rate limits, strict validation, health and Prometheus endpoints. See the [runbook](docs/RUNBOOK.md). |



<p align="center"><img src="docs/img/carousel.gif" alt="Tour: store, cart, multi-step checkout, payment with Pay Perk, processing, confirmation, learning and insights" width="100%"></p>

<table>
<tr><td align="center" width="50%"><a href="docs/img/slides/01-store.png"><img src="docs/img/slides/01-store.png" alt="A fictional store (light theme)" width="100%"></a><br><sub>A fictional store (light theme)</sub></td><td align="center" width="50%"><a href="docs/img/slides/02-cart.png"><img src="docs/img/slides/02-cart.png" alt="Cart with steppers, promo codes and Cart Boost" width="100%"></a><br><sub>Cart with steppers, promo codes and Cart Boost</sub></td></tr>
<tr><td align="center" width="50%"><a href="docs/img/slides/03-checkout.png"><img src="docs/img/slides/03-checkout.png" alt="Multi-step checkout: delivery step" width="100%"></a><br><sub>Multi-step checkout: delivery step</sub></td><td align="center" width="50%"><a href="docs/img/slides/04-payment.png"><img src="docs/img/slides/04-payment.png" alt="Payment with a Pay Perk" width="100%"></a><br><sub>Payment with a Pay Perk</sub></td></tr>
<tr><td align="center" width="50%"><a href="docs/img/slides/05-processing.png"><img src="docs/img/slides/05-processing.png" alt="Processing and the latency bar" width="100%"></a><br><sub>Processing and the latency bar</sub></td><td align="center" width="50%"><a href="docs/img/slides/06-confirmation.png"><img src="docs/img/slides/06-confirmation.png" alt="Confirmation, offer and Why this offer?" width="100%"></a><br><sub>Confirmation, offer and Why this offer?</sub></td></tr>
<tr><td align="center" width="50%"><a href="docs/img/slides/07-learn.png"><img src="docs/img/slides/07-learn.png" alt="Watch it learn" width="100%"></a><br><sub>Watch it learn</sub></td><td align="center" width="50%"><a href="docs/img/slides/08-insights.png"><img src="docs/img/slides/08-insights.png" alt="Insights" width="100%"></a><br><sub>Insights (light theme)</sub></td></tr>
</table>

<sub>Regenerate the slideshow and screenshots with `make screenshots`.</sub>

| Placements and sequencing | Campaign Studio | Experiments |
|---|---|---|
| ![Cart Boost](docs/img/cart-boost.png) | ![Studio](docs/img/studio.png) | ![Experiments](docs/img/experiments.png) |

## Architecture

```mermaid
flowchart LR
  subgraph Clients
    W[React website]
    S[tme.js on any page]
  end
  W & S -->|POST /v1/decide, /v1/feedback| API[FastAPI service]
  subgraph Service
    API --> E[Eligibility rules]
    E --> F[Feature space]
    F --> T{{Tiered scoring}}
    T -->|primary| P[Thompson sampling or GBM]
    T -->|fallback| L[Logistic] --> PO[Popularity] --> N[Show nothing]
    P & L & PO --> R[EV ranking x quality x guardrail]
    R --> B[Budget hold]
    B --> C[Creative bandit]
  end
  API --> DB[(SQLite, WAL)]
  SIM[Simulator and hidden rule] -.->|only for experiments| API
```

## Results

Measured results (all simulated, mean over 5 seeds with 95% intervals) are in [docs/RESULTS_SUMMARY.md](docs/RESULTS_SUMMARY.md), with method and limits in [docs/RESULTS.md](docs/RESULTS.md).

## Install and run

You need Python 3.12 and Node 22.

```bash
git clone https://github.com/ayushvarma7/aftercart.git
cd aftercart
make setup data train      # python env, download and clean the dataset, train the first model
make serve                 # API on http://127.0.0.1:8000   (leave running)
```

In a second terminal:

```bash
cd aftercart/web && npm install && npm run dev    # website on http://127.0.0.1:5173
```

Or with Docker (first start downloads the data and trains the model, a few minutes; the images run as a non-root user):

```bash
docker compose up          # website on http://localhost:8080
```

Try the plain-HTML store with the SDK (API must be running):

```bash
python3 -m http.server 8090 --directory examples/static-store    # http://127.0.0.1:8090
```

## Commands

| Command | What it does |
|---|---|
| `make test` | unit, integration, property and fuzz tests |
| `make gates` | lint, types, import rules, tests, model-quality gate, load test, web checks |
| `make e2e` | browser tests (desktop and mobile, accessibility, resilience) |
| `make chaos` | fault injection drills (writes `reports/chaos.json`) |
| `make soak` | 10 minute stability run (writes `reports/soak.json`) |
| `make results` | rerun the 5-seed experiments and rebuild the tables in `docs/RESULTS.md` |

## Project layout

```
backend/src/tme        the service: engine, policies, API, measurement
backend/src/tme_sim    the simulator and its hidden rule (never imported by tme)
backend/src/tme_data   dataset download, cleaning and mapping
web/                   React + TypeScript website and tests
sdk/tme.js             the embeddable script
examples/static-store  a plain HTML store using the SDK
config/                stores, advertisers, offers, policy settings (YAML, validated at startup)
reports/               results from real runs
docs/                  spec, data card, results, runbook, roadmap
```

## Sources

Industry context is from public material only: the company site and overview linked above. Methods: Thompson sampling for linear payoffs ([Agrawal and Goyal](https://arxiv.org/abs/1209.3352)), always-valid sequential testing ([Johari et al.](https://arxiv.org/abs/1512.04922)), off-policy evaluation checked against the Open Bandit Pipeline ([Saito et al.](https://arxiv.org/abs/2008.07146), data from [ZOZO Research](https://research.zozo.com/data.html)).

## Data and license

Shopper histories: [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), CC BY 4.0 (Chen, D., 2012). 
