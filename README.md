# Transaction Moment Engine

A small, working version of a **post-purchase offer engine**: the moment right after a shopper clicks "Pay", the system picks **one** extra offer to show (a free trial, parking near the venue, trip insurance), learns from whether the shopper accepts or declines, and explains why it chose it.

> Independent learning project. Inspired by the publicly described "Transaction Moment" model of e-commerce offers (popularized by companies such as Rokt). It is a simplified simulation, not affiliated with or endorsed by any company. All stores, advertisers and offers are fictional.

![Offer, explanation and learning](docs/img/learned.png)

## The idea

Right after paying, a shopper's attention and trust are at their peak. The page used to earn nothing. A platform can use it to show one relevant offer, and everyone gains if it is the *right* one:

- **Shopper**: sees one useful thing instead of generic ads.
- **Retailer**: earns a revenue share, so wants relevance, not spam.
- **Advertiser**: pays only when the shopper accepts.

Picking the right offer in milliseconds is a learning problem. For every checkout the engine:

1. filters offers that are not allowed (wrong store type, already bought, shown too often, budget used up),
2. scores the rest with a model that predicts the chance of acceptance,
3. shows the offer with the best expected revenue, or nothing if none is relevant enough,
4. updates itself from the shopper's click, immediately.

## Try it

The website is a fake shop you can actually check out from. Add something to the cart, pay with the pre-filled fake card, and an offer appears. Open **Why this offer?** to see every candidate and what pushed the score. Accept or decline, and **Watch it learn** shows how the shopper's scores and the global model moved. Use **Demo controls** to switch shopper, time of day and device, and replay the same order to see the offer change.

The **Insights** page runs a simulated crowd of shoppers and shows live metrics: acceptance, revenue per checkout, regret, and how fast each policy adapts to a brand-new offer or a change in shopper tastes.

## Install and run

You need Python 3.12 and Node 22.

```bash
git clone https://github.com/ayushvarma7/transaction-moment-engine.git
cd transaction-moment-engine
make setup data train      # python env, download and clean the dataset, train the first model
make serve                 # API on http://127.0.0.1:8000   (leave running)
```

In a second terminal:

```bash
cd transaction-moment-engine/web && npm install && npm run dev    # website on http://127.0.0.1:5173
```

Or with Docker, one command (first start downloads the data and trains the model, a few minutes):

```bash
docker compose up          # website on http://localhost:8080
```

## How it works, in short

- **Real shoppers, simulated reactions.** Shopper histories come from the public UCI Online Retail II dataset. Whether a shopper accepts an offer comes from a hidden rule the service never sees, so the engine has to learn it, as it would in real life.
- **Several ways to choose**: random, popularity, a logistic regression model, epsilon-greedy and Thompson sampling (which keeps learning online and handles brand-new offers).
- **Measured, not claimed**: policies are compared on identical simulated traffic with confidence intervals; off-policy evaluation and an A/B test harness are included. Best learned policies earn roughly 3x the revenue per checkout of random.

Full numbers, method and an honest list of limitations (acceptance is simulated, so results show learning ability, not real-world lift) are in [docs/RESULTS.md](docs/RESULTS.md).

## Project layout

```
backend/src/tme        the service: decision engine, policies, FastAPI API
backend/src/tme_sim    the simulator and its hidden rule (never imported by tme)
backend/src/tme_data   dataset download, cleaning and mapping
web/                   React + TypeScript website
config/                stores, advertisers, offers, policy settings (YAML)
reports/               results from real runs
docs/                  spec, data card, results
```

## Checks

`make test` runs the unit and integration tests. `make gates` adds linting, type checks, the model-quality gate and a load test (200 requests per second, p95 under 50 ms). `make e2e` runs the browser tests.

## Data and license

Data: UCI Online Retail II, CC BY 4.0 (Chen, D., 2012). No license file is included yet; the code is shared for learning.
