# Runbook

Operational notes for the Transaction Moment Engine (a fictional, educational project). Every number
below was measured by a command in this repository; nothing is estimated.

## Service level objectives

| SLO | Target | Measured | How |
|---|---|---|---|
| Decision latency, p95 | at most 50 ms | 3.3 ms (200 req/s for 30 s, 6,000 of 6,000 ok) | `make gate-perf`, [reports/load.json](../reports/load.json) |
| Decision latency, p99 | at most 100 ms | 11.0 ms (same run) | same |
| Checkout availability | 99.9% of checkouts complete | 100% in every chaos scenario below | `make chaos` |
| Soak stability | no failures, memory flat, latency flat for 10 minutes | 51,782 requests, 0 failures, RSS change -4.9% after warm-up, p95 5.6 ms to 7.4 ms | `make soak`, [reports/soak.json](../reports/soak.json) |

Error budget: at 99.9% a month allows about 43 minutes in which checkout may not complete. The
design goal is stricter: offers are an enhancement, so a failure anywhere in the decision path
must end in "no offer" or a cheaper model, never a failed order. The client enforces this with a
1.5 s hard timeout on `/decide`, an error boundary around every offer, and local fallbacks.

Latency measured on one machine (Apple M4) with the load client on the same host. Treat it as a
relative baseline, not a capacity promise.

## Health endpoints

| Endpoint | Meaning | Use |
|---|---|---|
| `GET /healthz` | process is up | liveness probe; restart on failure |
| `GET /readyz` | database reachable and at least one scoring model usable (200 or 503) | readiness probe; remove from rotation on 503 |
| `GET /metrics` | Prometheus text: requests, latency histogram, breaker state, log backlog, rate-limit rejections | scrape every 15 s |
| `GET /v1/metrics/drift` | score drift (PSI) and calibration error | the Insights page shows it; alert thresholds PSI 0.25, ECE 0.05 |

## Failure modes

Each row was injected by a test in `backend/tests/chaos` (run `make chaos`). 200 decisions per
scenario unless noted; budget is p95 within 250 ms and zero failed requests.

| Failure | Detection | Fallback | Recovery | Measured (p95, failures, tiers) |
|---|---|---|---|---|
| Model slow (400 ms per score) | per-stage timeout (40 ms) then circuit breaker after 5 failures; `tme_breaker_open{policy}` | next tier: logistic, then popularity, then static prior; tier stored per decision | breaker half-opens after 10 s and closes on one success | 5.7 ms, 0 failures, 200 on `logistic` |
| Model raises | exception caught per tier; `/readyz` lists `open_breakers` | same chain | restore model; breaker closes on the next successful probe (40 of 40 back on `primary`) | 1.7 ms, 0 failures, 200 on `logistic` |
| Corrupt or missing model file | checksum and schema check at load; `/readyz` shows `models.<name>=false` | policy that needs the file is skipped; popularity answers; no zero-weight model is ever served | fix the file and restart | 1.4 ms, 0 failures, 200 on `popularity` (logistic requested) |
| Database locked | write fails fast (100 ms busy timeout) | log writes go to a bounded in-memory backlog, replayed in order; feedback still works from memory | backlog drains on the next successful write or at shutdown | 6.8 ms, 0 failures, max 122 ms (first locked write), 1,420 statements deferred, 0 left after recovery, 0 dropped, no rows lost |
| Database unavailable | `/readyz` returns 503 with `database=false`; `tme_log_backlog` grows | last known shopper profile served from cache; decisions and feedback continue in memory | reconnect; backlog flushes | 5.6 ms, 0 failures, 60 of 60 on `primary` |
| Live metrics stream drops | client sees the SSE close | Insights shows "reconnecting", then reopens with exponential backoff | automatic | decisions unaffected (200), reconnect receives data |
| A metrics query fails mid-stream | exception inside the stream | the stream sends a `: degraded` comment and keeps going | next tick succeeds | stream continues |
| `/decide` slow, failing or unreachable from the browser | client hard timeout 1.5 s | page and SDK render no offer; the order completes | automatic | Playwright: checkout completes with the API aborted, returning 500, or hanging |
| Burst of requests | token buckets: 400 req/s per IP, 20 req/s per shopper (burst 800 and 60) | HTTP 429 with `Retry-After` | tokens refill | covered by tests |
| Scripted feedback burst from one shopper | more than 20 feedbacks in a few seconds | recorded, not learned (`learned=false`) | none needed | `tme_bot_filtered_total` |
| Bad config edit | startup validation (pydantic) names file, entry and field | process refuses to start with one readable line | fix YAML | `tests/unit/test_config_validation.py` |

### Not covered

- Shoppers never seen by this process get a 404 during a full database outage (their profile
  cannot be read). The client treats that as "no offer".
- A model that returns plausible but wrong probabilities is not caught by the breaker. The drift
  panel (PSI and calibration) is the detector for that, and it alerts but does not switch models.
- The load and soak numbers come from a single process on one machine. Multi-process and
  multi-host behaviour (shared budget ledger, shared model state) is not tested.
- The checked-in GBM artifact is not copied into the Docker image, so the container starts with
  `gbm` unavailable and reports it in `/readyz`. The service runs on the other policies.

## Integrity checks

| Property | Check |
|---|---|
| Budget never overspent under concurrency | 50 parallel holds and 50 parallel decide-and-accept requests (`tests/integration/test_integrity.py`), plus a Hypothesis property over random reserve and settle sequences |
| Feedback counted once | idempotency key, database duplicate check, late and out-of-order feedback tests |
| Model updates thread safe | parallel update test checks update count, finite values, positive definite matrix |
| Schema migrations | versioned with `PRAGMA user_version`, one transaction each, rollback test |
| Same seed, same result | `tests/integration/test_determinism.py` (three policies) |
| No 5xx for any schema-valid input | schemathesis fuzzing (`tests/fuzz`) and a Hypothesis test over random decide requests |

## Common operations

| Task | Command |
|---|---|
| Is it ready? | `curl localhost:8000/readyz` |
| Which tier is serving? | `curl localhost:8000/metrics \| grep tme_breaker_open`; the `tier` field on every `/v1/decide` response; `SELECT tier, count(*) FROM decisions GROUP BY tier` |
| Reload YAML without restart | `POST /v1/admin/reload` (learned state is kept) |
| Run the failure drills | `make chaos` |
| Run the 10 minute soak | `make soak` (set `SOAK_SECONDS` to shorten) |
| Rate limits | `TME_RATE_IP`, `TME_BURST_IP`, `TME_RATE_SHOPPER`, `TME_BURST_SHOPPER`; `TME_RATE_LIMIT=0` disables them (tests only) |
| Allow another browser origin | `TME_CORS_ORIGINS=https://shop.example` (localhost is always allowed) |

Docker note: the images run as a non-root user. A data volume created by an older root-owned image
must be recreated once (`docker compose down -v`).
