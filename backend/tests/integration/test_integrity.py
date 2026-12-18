from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from tme.api import schemas as S
from tme.api.app import create_app
from tme.api.service import Service, utc_day
from tme.config import data_dir
from tme.core.state import BudgetLedger
from tme.storage.db import MIGRATIONS, Database

pytestmark = pytest.mark.skipif(
    not (data_dir() / "processed" / "personas.json").exists(), reason="run `make data` first"
)

BASE = {
    "shopper_id": "shp_demo_ayush",
    "retailer_id": "stagepass",
    "items": [{"product_id": "sp_104", "category": "concert", "price": 89.0, "qty": 2}],
    "device": "mobile",
    "client_time": {"local_hour": 20, "weekday": 4, "time_travel": False},
    "policy": "popularity",
}


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(Service(str(tmp_path / "t.db")))) as c:
        yield c


def shown(client: TestClient) -> dict:  # type: ignore[type-arg]
    for _ in range(30):
        d: dict = client.post("/v1/decide", json=BASE).json()  # type: ignore[type-arg]
        if d["offer"]:
            return d
    raise AssertionError("no offer shown")


# ---------------------------------------------------------------- feedback validation
def test_unknown_decision_is_404_and_invalid_outcome_is_422(client: TestClient) -> None:
    r = client.post("/v1/feedback", json={"decision_id": "dec_nope", "outcome": "accept"})
    assert r.status_code == 404
    r = client.post("/v1/feedback", json={"decision_id": "x", "outcome": "explode"})
    assert r.status_code == 422


def test_feedback_for_a_decision_with_no_offer_is_rejected(client: TestClient) -> None:
    client.put(
        "/v1/retailers/stagepass/settings",
        json={
            "max_offers_per_session": 4,
            "max_abandon_rate": 0.02,
            "placements_enabled": ["cart"],
            "excluded_categories": [],
            "excluded_advertisers": [],
        },
    )
    d = client.post("/v1/decide", json=BASE).json()
    assert d["offer"] is None
    r = client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
    assert r.status_code == 422


def test_double_accept_counts_once(client: TestClient) -> None:
    svc = client.app.state.service  # type: ignore[attr-defined]
    d = shown(client)
    body = {"decision_id": d["decision_id"], "outcome": "accept"}
    a, b = client.post("/v1/feedback", json=body), client.post("/v1/feedback", json=body)
    assert a.json()["recorded"] is True and b.json()["duplicate"] is True
    n = svc.db.one("SELECT COUNT(*) AS n FROM feedback WHERE decision_id=?", (d["decision_id"],))
    assert n["n"] == 1
    o = svc.engine.offers[d["offer"]["offer_id"]]
    assert svc.engine.ledger.spent(o.advertiser, utc_day(time.time())) == pytest.approx(o.payout)


def test_idempotency_key_replays_the_first_answer(client: TestClient) -> None:
    d = shown(client)
    body = {"decision_id": d["decision_id"], "outcome": "accept", "idempotency_key": "k-1"}
    first = client.post("/v1/feedback", json=body).json()
    again = client.post("/v1/feedback", json=body).json()
    assert first["recorded"] is True and again["duplicate"] is True and again["recorded"] is True


def test_feedback_outside_the_attribution_window_is_rejected(client: TestClient) -> None:
    svc = client.app.state.service  # type: ignore[attr-defined]
    d = shown(client)
    svc.db.exec(
        "UPDATE decisions SET created_at=? WHERE decision_id=?",
        (time.time() - 3 * 3600, d["decision_id"]),
    )
    r = client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
    assert r.status_code == 422 and "attribution" in r.json()["detail"]


def test_late_feedback_after_a_restart_is_recorded_but_not_learned(tmp_path: Path) -> None:
    db = str(tmp_path / "t.db")
    s1 = Service(db)
    with TestClient(create_app(s1)) as c:
        d = shown(c)
    s2 = Service(db)  # restart: pending decisions live in memory and are gone
    with TestClient(create_app(s2)) as c:
        r = c.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
        assert r.status_code == 200 and r.json()["recorded"] and not r.json()["learned"]


def test_out_of_order_feedback_across_decisions(client: TestClient) -> None:
    ds = [shown(client) for _ in range(4)]
    for d in reversed(ds):  # answered in the opposite order from how they were shown
        r = client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "ignore"})
        assert r.json()["recorded"]


# ---------------------------------------------------------------- concurrency
def test_ledger_never_overspends_under_50_parallel_holds() -> None:
    led = BudgetLedger()
    cap, amount = 100.0, 10.0
    ok: list[bool] = []

    def go(i: int) -> None:
        got = led.reserve(f"h{i}", "adv", "o", "d", amount, cap)
        ok.append(got)
        if got:
            led.settle(f"h{i}", True)

    with ThreadPoolExecutor(50) as ex:
        list(ex.map(go, range(50)))
    assert sum(ok) == 10
    assert led.spent("adv", "d") <= cap
    assert led.spent("adv", "d") == pytest.approx(100.0)


def test_budgets_hold_with_50_concurrent_decide_and_accept(client: TestClient) -> None:
    svc = client.app.state.service  # type: ignore[attr-defined]
    cmp = client.post(
        "/v1/campaigns",
        json={
            "advertiser_id": "streambox",
            "title": "Capped promo",
            "body": "Hurry, limited.",
            "cta": "Take it",
            "category": "streaming",
            "kind": "offer",
            "bid": 100.0,
            "daily_budget": 300.0,
            "verticals": ["ticketing"],
        },
    ).json()
    oid = cmp["offer_id"]
    accepted: list[int] = []

    def go(i: int) -> None:
        req = S.DecideRequest(**{**BASE, "shopper_id": f"shp_demo_ayush"})  # noqa: F541
        d = svc.decide(req)
        if d.offer and d.offer.offer_id == oid:
            svc.feedback(S.FeedbackRequest(decision_id=d.decision_id, outcome="accept"))
            accepted.append(1)

    with ThreadPoolExecutor(50) as ex:
        list(ex.map(go, range(50)))
    spent = svc.engine.ledger.spent_offer(oid, utc_day(time.time()))
    assert spent <= 300.0 + 1e-9
    assert spent == pytest.approx(100.0 * len(accepted))


def test_model_updates_are_thread_safe(client: TestClient) -> None:
    """Updates are order dependent (online Newton step), so check invariants, not equality."""
    svc = client.app.state.service  # type: ignore[attr-defined]
    pol = svc.engine.policies["lin_ts"]
    rng = np.random.default_rng(0)
    xs = rng.random((400, svc.engine.features.dim))
    ys = rng.random(400) < 0.2
    offer = next(iter(svc.engine.offers.values()))
    before = pol.n_updates
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(lambda i: pol.update(xs[i], offer, bool(ys[i])), range(400)))
    assert pol.n_updates == before + 400  # every update applied exactly once
    assert np.all(np.isfinite(pol.theta)) and np.all(np.isfinite(pol.Ainv))
    assert np.allclose(pol.A, pol.A.T)
    assert np.linalg.eigvalsh(pol.A).min() > 0  # precision matrix stays positive definite


# ---------------------------------------------------------------- migrations / WAL
def test_wal_is_enabled_and_migrations_are_versioned(tmp_path: Path) -> None:
    db = Database(str(tmp_path / "w.db"))
    assert db.query("PRAGMA journal_mode")[0]["journal_mode"] == "wal"
    assert db.schema_version() == MIGRATIONS[-1][0]
    db.close()


def test_old_database_is_migrated_in_place(tmp_path: Path) -> None:
    p = str(tmp_path / "old.db")
    con = sqlite3.connect(p)
    con.executescript(
        "CREATE TABLE decisions(decision_id TEXT PRIMARY KEY, order_id TEXT, shopper_id TEXT,"
        " policy TEXT, policy_version TEXT, chosen_offer_id TEXT, p_accept REAL, p_std REAL,"
        " expected_value REAL, propensity REAL, explore INTEGER, fallback_used INTEGER,"
        " candidates TEXT, latency_ms REAL, source TEXT, rule_version TEXT, n_eligible INTEGER,"
        " segment TEXT, device TEXT, vertical TEXT, local_hour INTEGER, created_at REAL,"
        " seq INTEGER, logged_at REAL);"
        "INSERT INTO decisions(decision_id) VALUES('old1');"
    )
    con.commit()
    con.close()
    db = Database(p)
    row = db.one("SELECT placement, tier FROM decisions WHERE decision_id='old1'")
    assert row == {"placement": "confirmation", "tier": "primary"}
    assert db.schema_version() == MIGRATIONS[-1][0]


def test_failed_migration_rolls_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import tme.storage.db as m

    monkeypatch.setattr(
        m, "MIGRATIONS", [*m.MIGRATIONS, (99, ["CREATE TABLE t99(x)", "BOGUS SQL"])]
    )
    with pytest.raises(sqlite3.OperationalError):
        Database(str(tmp_path / "f.db"))
    con = sqlite3.connect(str(tmp_path / "f.db"))
    assert con.execute("PRAGMA user_version").fetchone()[0] != 99
    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name='t99'").fetchall()
    _ = threading  # keep import used
