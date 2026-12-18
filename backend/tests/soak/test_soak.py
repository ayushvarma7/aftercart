"""Soak test: sustained traffic for SOAK_SECONDS (default 600 = 10 minutes).

Drives decide + feedback at a steady rate and samples memory (RSS) and latency every window.
Pass criteria: no failed request, RSS growth after warm-up under 30%, last-window p95 within
2x the first-window p95 and under the 50 ms SLO. Writes reports/soak.json. Run: make soak
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from tme.api.app import create_app
from tme.api.service import Service
from tme.config import data_dir, repo_root

pytestmark = [
    pytest.mark.soak,
    pytest.mark.skipif(
        not (data_dir() / "processed" / "personas.json").exists(), reason="run `make data` first"
    ),
]

SECONDS = float(os.environ.get("SOAK_SECONDS", 600))
WINDOW = max(SECONDS / 20, 3.0)
RATE = float(os.environ.get("SOAK_RPS", 100))
RETAILERS = ["stagepass", "threadline", "farway", "voltcart", "pantrynow"]


def rss_mb() -> float:
    out = subprocess.check_output(["ps", "-o", "rss=", "-p", str(os.getpid())])
    return int(out.strip()) / 1024.0


def test_soak(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TME_RATE_LIMIT", "0")
    c = TestClient(create_app(Service(str(tmp_path / "soak.db"))))
    guests = [c.post("/v1/shoppers", json={}).json()["shopper_id"] for _ in range(400)]
    rng = np.random.default_rng(7)
    windows: list[dict[str, Any]] = []
    lat: list[float] = []
    failures = n = 0
    start = win_start = time.perf_counter()
    while time.perf_counter() - start < SECONDS:
        tick = time.perf_counter()
        body = {
            "shopper_id": guests[int(rng.integers(len(guests)))],
            "retailer_id": RETAILERS[int(rng.integers(len(RETAILERS)))],
            "items": [
                {"product_id": "p", "category": "concert", "price": float(rng.uniform(10, 300))}
            ],
            "device": ["mobile", "desktop", "tablet"][int(rng.integers(3))],
            "client_time": {"local_hour": int(rng.integers(24)), "weekday": int(rng.integers(7))},
        }
        t = time.perf_counter()
        r = c.post("/v1/decide", json=body)
        lat.append((time.perf_counter() - t) * 1000)
        n += 1
        if r.status_code != 200:
            failures += 1
        else:
            d = r.json()
            if d["offer"]:
                outcome = "accept" if rng.random() < d["p_accept"] else "ignore"
                f = c.post(
                    "/v1/feedback", json={"decision_id": d["decision_id"], "outcome": outcome}
                )
                failures += f.status_code != 200
        if time.perf_counter() - win_start >= WINDOW:
            windows.append(
                {
                    "t_s": round(time.perf_counter() - start),
                    "requests": len(lat),
                    "p50_ms": round(float(np.percentile(lat, 50)), 2),
                    "p95_ms": round(float(np.percentile(lat, 95)), 2),
                    "p99_ms": round(float(np.percentile(lat, 99)), 2),
                    "rss_mb": round(rss_mb(), 1),
                }
            )
            lat, win_start = [], time.perf_counter()
        time.sleep(max(1.0 / RATE - (time.perf_counter() - tick), 0))

    warm = windows[2:] or windows
    growth = (warm[-1]["rss_mb"] - warm[0]["rss_mb"]) / warm[0]["rss_mb"]
    result = {
        "seconds": SECONDS,
        "requests": n,
        "failures": failures,
        "rss_growth_after_warmup": round(growth, 3),
        "first_p95_ms": windows[0]["p95_ms"],
        "last_p95_ms": windows[-1]["p95_ms"],
        "windows": windows,
    }
    (repo_root() / "reports" / "soak.json").write_text(json.dumps(result, indent=1))
    assert failures == 0
    assert growth < 0.30, f"memory grew {growth:.0%}"
    assert windows[-1]["p95_ms"] <= max(2 * windows[0]["p95_ms"], 5.0)
    assert windows[-1]["p95_ms"] <= 50.0
