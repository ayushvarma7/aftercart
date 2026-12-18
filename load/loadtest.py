"""Open-loop load test for POST /v1/decide: constant arrival rate, p95 latency gate.

  python load/loadtest.py --url http://127.0.0.1:8000 --rps 200 --seconds 30 --p95-ms 50 \
      --out reports/load.json

Open loop (requests are launched on a schedule regardless of earlier responses) so a slow server
shows up as latency rather than silently lowering the rate.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
import time
from pathlib import Path

import httpx

SHOPPERS = ["shp_demo_ayush", "shp_demo_dev", "shp_demo_jessica", "shp_demo_sam", "shp_demo_lena", "shp_demo_jo"]
STORES = {
    "stagepass": ("concert", 89.0),
    "threadline": ("apparel", 64.0),
    "farway": ("flight", 240.0),
    "voltcart": ("electronics", 120.0),
    "pantrynow": ("grocery", 38.0),
}


def payload(rng: random.Random, policy: str | None) -> dict:
    store = rng.choice(list(STORES))
    cat, price = STORES[store]
    body = {
        "shopper_id": rng.choice(SHOPPERS),
        "retailer_id": store,
        "items": [{"product_id": f"{store[:2]}_100", "category": cat, "price": price, "qty": rng.randint(1, 3)}],
        "device": rng.choice(["mobile", "desktop", "tablet"]),
        "client_time": {"local_hour": rng.randint(0, 23), "weekday": rng.randint(0, 6), "time_travel": True},
    }
    if policy:
        body["policy"] = policy
    return body


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--rps", type=int, default=200)
    ap.add_argument("--seconds", type=int, default=30)
    ap.add_argument("--p95-ms", type=float, default=50.0)
    ap.add_argument("--policy", default=None)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    rng = random.Random(a.seed)
    lat: list[float] = []
    errors = 0
    limits = httpx.Limits(max_connections=400, max_keepalive_connections=400)
    async with httpx.AsyncClient(base_url=a.url, timeout=10.0, limits=limits) as client:

        async def one(body: dict) -> None:
            nonlocal errors
            t0 = time.perf_counter()
            try:
                r = await client.post("/v1/decide", json=body)
                if r.status_code != 200:
                    errors += 1
                    return
            except httpx.HTTPError:
                errors += 1
                return
            lat.append((time.perf_counter() - t0) * 1000.0)

        total = a.rps * a.seconds
        start = time.perf_counter()
        tasks = []
        for i in range(total):
            delay = start + i / a.rps - time.perf_counter()
            if delay > 0:
                await asyncio.sleep(delay)
            tasks.append(asyncio.create_task(one(payload(rng, a.policy))))
        await asyncio.gather(*tasks)
        wall = time.perf_counter() - start

    lat.sort()

    def q(p: float) -> float:
        return lat[min(len(lat) - 1, int(p * len(lat)))] if lat else float("nan")

    res = {
        "args": vars(a),
        "sent": total,
        "ok": len(lat),
        "errors": errors,
        "achieved_rps": round(len(lat) / wall, 1),
        "p50_ms": round(q(0.50), 2),
        "p95_ms": round(q(0.95), 2),
        "p99_ms": round(q(0.99), 2),
        "max_ms": round(lat[-1], 2) if lat else None,
    }
    print(json.dumps(res, indent=2))
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=2))
    ok = errors == 0 and res["p95_ms"] <= a.p95_ms
    print("PASS" if ok else "FAIL", f"(p95 {res['p95_ms']} ms vs limit {a.p95_ms} ms, errors {errors})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
