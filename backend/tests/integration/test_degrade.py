from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from tme.api.app import create_app
from tme.api.service import Service
from tme.config import data_dir
from tme.core.breaker import CircuitBreaker

pytestmark = pytest.mark.skipif(
    not (data_dir() / "processed" / "personas.json").exists(), reason="run `make data` first"
)

BASE = {
    "shopper_id": "shp_demo_ayush",
    "retailer_id": "stagepass",
    "items": [{"product_id": "sp_104", "category": "concert", "price": 89.0, "qty": 2}],
    "device": "mobile",
    "client_time": {"local_hour": 20, "weekday": 4, "time_travel": False},
    "policy": "lin_ts",
}


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(Service(str(tmp_path / "t.db")))) as c:
        yield c


def eng(c: TestClient):  # type: ignore[no-untyped-def]
    return c.app.state.service.engine  # type: ignore[attr-defined]


def test_healthy_decisions_are_primary_tier(client: TestClient) -> None:
    d = client.post("/v1/decide", json=BASE).json()
    assert d["tier"] == "primary" and d["fallback_used"] is False


def test_scoring_exception_degrades_to_logistic_and_logs_tier(client: TestClient) -> None:
    e = eng(client)

    def boom(*a, **k):  # type: ignore[no-untyped-def]
        raise RuntimeError("model exploded")

    e.policies["lin_ts"].score = boom
    d = client.post("/v1/decide", json=BASE).json()
    assert d["tier"] == "logistic" and d["fallback_used"] is True
    row = e.sink.db.one("SELECT tier FROM decisions WHERE decision_id=?", (d["decision_id"],))
    assert row["tier"] == "logistic"
    fb = client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
    assert fb.status_code == 200


def test_nan_scores_are_rejected_not_served(client: TestClient) -> None:
    e = eng(client)
    real = e.policies["lin_ts"].score

    def nan_scores(X, offers, rng):  # type: ignore[no-untyped-def]
        s = real(X, offers, rng)
        s.p = np.full_like(s.p, np.nan)
        return s

    e.policies["lin_ts"].score = nan_scores
    d = client.post("/v1/decide", json=BASE).json()
    assert d["tier"] != "primary" and 0.0 <= d["p_accept"] <= 1.0


def test_all_models_failing_still_completes_with_static_tier(client: TestClient) -> None:
    e = eng(client)

    def boom(*a, **k):  # type: ignore[no-untyped-def]
        raise RuntimeError("x")

    for p in e.policies.values():
        p.score = boom
    r = client.post("/v1/decide", json=BASE)
    assert r.status_code == 200 and r.json()["tier"] == "static"


def test_slow_model_times_out_and_opens_the_breaker(client: TestClient) -> None:
    e = eng(client)
    real = e.policies["lin_ts"].score

    def slow(X, offers, rng):  # type: ignore[no-untyped-def]
        time.sleep(0.2)
        return real(X, offers, rng)

    e.policies["lin_ts"].score = slow
    lat = []
    for _ in range(8):
        t = time.perf_counter()
        d = client.post("/v1/decide", json=BASE).json()
        lat.append((time.perf_counter() - t) * 1000)
        assert d["tier"] != "primary"
    assert e.breaker("lin_ts").state == "open"
    # once open the slow model is not even tried: latency is back inside the budget
    assert max(lat[-3:]) < 100


def test_breaker_state_machine() -> None:
    b = CircuitBreaker(threshold=2, cooldown_s=0.05)
    assert b.allow()
    b.failure()
    assert b.allow()
    b.failure()
    assert b.state == "open" and not b.allow()
    time.sleep(0.06)
    assert b.state == "half_open" and b.allow()
    b.success()
    assert b.state == "closed"
