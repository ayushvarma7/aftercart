"""Chaos tests: break one dependency at a time and check that checkout still works.

Every scenario fires real HTTP requests (in-process ASGI) and asserts the same contract:
  1. every /decide returns 200 (checkout never breaks),
  2. p95 wall latency stays within the budget,
  3. the degraded tier is recorded per decision,
and writes its measured numbers to reports/chaos.json (used by docs/RUNBOOK.md).
Run: make chaos
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from tme.api.app import create_app
from tme.api.service import Service
from tme.config import data_dir, repo_root

pytestmark = [
    pytest.mark.chaos,
    pytest.mark.skipif(
        not (data_dir() / "processed" / "personas.json").exists(), reason="run `make data` first"
    ),
]

BASE = {
    "shopper_id": "shp_demo_ayush",
    "retailer_id": "stagepass",
    "items": [{"product_id": "sp_104", "category": "concert", "price": 89.0, "qty": 2}],
    "device": "mobile",
    "client_time": {"local_hour": 20, "weekday": 4, "time_travel": False},
    "policy": "lin_ts",
}
N = 200
P95_BUDGET_MS = 250.0  # what a checkout page can tolerate before the client gives up on offers
RESULTS: dict[str, Any] = {}


@pytest.fixture(autouse=True)
def _no_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TME_RATE_LIMIT", "0")


@pytest.fixture(scope="module", autouse=True)
def _write_report() -> Any:
    yield
    out = repo_root() / "reports" / "chaos.json"
    out.write_text(
        json.dumps({"budget_p95_ms": P95_BUDGET_MS, "n_per_scenario": N, **RESULTS}, indent=1)
    )


def make(tmp: Path) -> TestClient:
    c = TestClient(create_app(Service(str(tmp / "chaos.db"))))
    # fresh guests up front (before any fault is injected) so frequency caps do not hide the scorer
    c.guests = [c.post("/v1/shoppers", json={}).json()["shopper_id"] for _ in range(N + 10)]  # type: ignore[attr-defined]
    svc = c.app.state.service  # type: ignore[attr-defined]
    for g in c.guests:  # type: ignore[attr-defined]
        svc.shopper_row(g)  # profiles seen once stay available if the database later disappears
    return c


def fire(
    c: TestClient, n: int = N, start: int = 0, body: dict[str, Any] | None = None
) -> dict[str, Any]:
    lat, tiers, bad = [], {}, 0
    for _i in range(n):
        t = time.perf_counter()
        r = c.post(
            "/v1/decide",
            json={
                **(body or BASE),
                "shopper_id": c.guests[(start + _i) % len(c.guests)],  # type: ignore[attr-defined]
            },
        )
        lat.append((time.perf_counter() - t) * 1000)
        if r.status_code != 200:
            bad += 1
            continue
        d = r.json()
        # a shopper who has exhausted every offer's cap gets "nothing to show", which never
        # reaches the scorer; count tiers only for decisions that did
        key = d["tier"] if d["offer"] else "no_offer"
        tiers[key] = tiers.get(key, 0) + 1
        if d["offer"]:  # complete the checkout loop too
            f = c.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "ignore"})
            bad += f.status_code != 200
    return {
        "requests": n,
        "failures": bad,
        "p50_ms": round(float(np.percentile(lat, 50)), 1),
        "p95_ms": round(float(np.percentile(lat, 95)), 1),
        "max_ms": round(max(lat), 1),
        "tiers": tiers,
    }


def check(name: str, res: dict[str, Any], budget: float = P95_BUDGET_MS) -> None:
    RESULTS[name] = res
    assert res["failures"] == 0, res
    assert res["p95_ms"] <= budget, res


def test_baseline(tmp_path: Path) -> None:
    res = fire(make(tmp_path))
    check("baseline", res)
    assert res["tiers"].get("primary", 0) > 5


def test_model_latency_times_out_and_degrades(tmp_path: Path) -> None:
    c = make(tmp_path)
    pol = c.app.state.service.engine.policies["lin_ts"]  # type: ignore[attr-defined]
    real = pol.score

    def slow(*a: Any, **k: Any) -> Any:
        time.sleep(0.4)
        return real(*a, **k)

    pol.score = slow
    res = fire(c)
    check("model_latency_400ms", res)
    assert res["tiers"].get("primary", 0) == 0 and res["tiers"].get("logistic", 0) > 0
    rows = c.app.state.service.db.query(  # type: ignore[attr-defined]
        "SELECT DISTINCT tier FROM decisions WHERE chosen_offer_id IS NOT NULL"
    )
    assert {r["tier"] for r in rows} <= {"logistic", "popularity", "static"}


def test_model_exception_opens_breaker_and_recovers(tmp_path: Path) -> None:
    c = make(tmp_path)
    svc = c.app.state.service  # type: ignore[attr-defined]
    pol = svc.engine.policies["lin_ts"]
    real = pol.score

    def boom(*a: Any, **k: Any) -> Any:
        raise RuntimeError("model exploded")

    pol.score = boom
    res = fire(c)
    check("model_exception", res)
    assert "lin_ts" in c.get("/readyz").json()["open_breakers"]
    pol.score = real
    svc.engine.breaker("lin_ts").cooldown_s = 0.0  # let the half-open probe through immediately
    after = fire(c, 40, start=100)
    check("model_recovery", after)
    assert after["tiers"].get("primary", 0) > 0 and set(after["tiers"]) <= {"primary", "no_offer"}


def test_corrupt_and_missing_model_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = tmp_path / "data"
    (d / "models").mkdir(parents=True)
    (d / "processed").symlink_to(data_dir() / "processed")
    for extra in ("raw",):
        if (data_dir() / extra).exists():
            (d / extra).symlink_to(data_dir() / extra)
    (d / "models" / "lr.json").write_text("{ this is not json")
    shutil.copy(data_dir() / "models" / "gbm.joblib", d / "models" / "gbm.joblib")  # no sidecar
    monkeypatch.setenv("TME_DATA_DIR", str(d))
    c = make(tmp_path)
    ready = c.get("/readyz").json()
    assert ready["models"]["logistic"] is False and ready["models"]["gbm"] is False
    check("corrupt_or_missing_models", fire(c))  # lin_ts does not need the files at runtime
    res = fire(c, body={**BASE, "policy": "logistic"})
    check("corrupt_or_missing_models_logistic_policy", res)
    assert res["tiers"].get("primary", 0) == 0  # never the broken model; popularity or nothing


def test_database_locked_defers_writes_then_replays(tmp_path: Path) -> None:
    c = make(tmp_path)
    svc = c.app.state.service  # type: ignore[attr-defined]
    fire(c, 5)
    lock = sqlite3.connect(svc.db.path, timeout=0)
    lock.execute("BEGIN EXCLUSIVE")
    try:
        res = fire(c)
        backlog = len(svc.db.pending)
        ready = c.get("/readyz")
    finally:
        lock.rollback()
        lock.close()
    time.sleep(svc.db.RETRY_AFTER_S + 0.1)
    svc.db.flush_pending()
    res["backlog_during_lock"] = backlog
    res["backlog_after_recovery"] = len(svc.db.pending)
    res["dropped"] = svc.db.dropped_total
    check("database_locked", res)
    assert backlog > 0 and ready.status_code == 200
    assert res["backlog_after_recovery"] == 0 and res["dropped"] == 0
    n_logged = svc.db.one("SELECT COUNT(*) AS c FROM decisions")["c"]
    assert n_logged == 5 + N  # nothing was lost


def test_database_unavailable_checkout_survives_and_readiness_fails(tmp_path: Path) -> None:
    c = make(tmp_path)
    svc = c.app.state.service  # type: ignore[attr-defined]
    real = svc.db.conn

    class Gone:
        def __getattr__(self, name: str) -> Callable[..., Any]:
            def fail(*a: Any, **k: Any) -> Any:
                raise sqlite3.OperationalError("unable to open database file")

            return fail

    svc.db.conn = Gone()
    try:
        res = fire(c, 60)
        ready = c.get("/readyz")
    finally:
        svc.db.conn = real
    check("database_unavailable", res)
    assert ready.status_code == 503 and ready.json()["database"] is False
    assert c.get("/healthz").status_code == 200  # liveness is independent of dependencies
    svc.db.RETRY_AFTER_S = 0.0
    svc.db.flush_pending()
    assert len(svc.db.pending) == 0


class LiveServer:
    """The app on a real socket: httpx's ASGI transport buffers streams, so SSE needs this."""

    def __init__(self, app: Any) -> None:
        import socket
        import threading

        import uvicorn

        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        self.port = sock.getsockname()[1]
        sock.close()
        self.server = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="error")
        )
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        for _ in range(100):
            if self.server.started:
                break
            time.sleep(0.05)

    def stop(self) -> None:
        self.server.should_exit = True
        self.thread.join(5)


def first_event(base: str, path: str) -> str:
    with httpx.stream("GET", base + path, timeout=10) as s:
        for line in s.iter_lines():
            if line.startswith((":", "data:")):
                return line[:10]
    return ""


def test_sse_drop_does_not_affect_decisions_and_reconnect_works(tmp_path: Path) -> None:
    c = make(tmp_path)
    srv = LiveServer(c.app)
    base = f"http://127.0.0.1:{srv.port}"
    try:
        first = first_event(base, "/v1/metrics/stream?window=60")  # client closes mid-stream
        decide = httpx.post(base + "/v1/decide", json={**BASE, "shopper_id": c.guests[0]})  # type: ignore[attr-defined]
        second = first_event(base, "/v1/metrics/stream?window=60")  # reconnect
    finally:
        srv.stop()
    RESULTS["sse_drop"] = {"first": first, "decide": decide.status_code, "after_reconnect": second}
    assert first.startswith("data:") and second.startswith("data:") and decide.status_code == 200


def test_sse_survives_a_failing_query(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    c = make(tmp_path)
    from tme.measurement import live

    calls = {"n": 0}
    real = live.summary

    def flaky(*a: Any, **k: Any) -> Any:
        calls["n"] += 1
        if calls["n"] == 1:
            raise sqlite3.OperationalError("database is locked")
        return real(*a, **k)

    monkeypatch.setattr(live, "summary", flaky)
    srv = LiveServer(c.app)
    got: list[str] = []
    try:
        with httpx.stream("GET", f"http://127.0.0.1:{srv.port}/v1/metrics/stream", timeout=10) as s:
            for line in s.iter_lines():
                if line.startswith((":", "data:")):
                    got.append(line[:10])
                if len(got) == 2:
                    break
    finally:
        srv.stop()
    RESULTS["sse_failing_query"] = {"events": got}
    assert got[0] == ": degraded" and got[1].startswith("data:")


def test_unused_env() -> None:
    assert os.environ.get("TME_RATE_LIMIT") == "0"
