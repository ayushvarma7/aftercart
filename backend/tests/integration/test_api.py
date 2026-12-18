from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tme.api.app import create_app
from tme.api.service import Service
from tme.config import data_dir

pytestmark = pytest.mark.skipif(
    not (data_dir() / "processed" / "personas.json").exists(), reason="run `make data` first"
)

ORDER = {
    "shopper_id": "shp_demo_ayush",
    "retailer_id": "stagepass",
    "items": [{"product_id": "sp_104", "category": "concert", "price": 89.0, "qty": 2}],
    "device": "mobile",
    "client_time": {"local_hour": 20, "weekday": 4, "time_travel": False},
    "policy": "popularity",
}


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    app = create_app(Service(str(tmp_path / "t.db")))
    with TestClient(app) as c:
        yield c


def test_health_and_catalog(client: TestClient) -> None:
    h = client.get("/v1/health").json()
    assert h["status"] == "ok" and "popularity" in h["policies"]
    stores = client.get("/v1/stores").json()
    assert {s["id"] for s in stores} == {
        "stagepass",
        "threadline",
        "farway",
        "voltcart",
        "pantrynow",
    }
    prods = client.get("/v1/stores/stagepass/products").json()
    assert len(prods) == 24 and {"product_id", "name", "price", "category"} <= set(prods[0])
    assert client.get("/v1/stores/nope/products").status_code == 404
    offers = client.get("/v1/offers").json()
    assert len(offers) == 33


def test_decide_feedback_flow(client: TestClient) -> None:
    r = client.post("/v1/decide", json=ORDER)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["offer"] and d["decision_id"].startswith("dec_")
    assert 0 < d["propensity"] <= 1 and d["latency_ms"] >= 0
    ex = d["explanation"]
    assert any(c["eligible"] for c in ex["candidates"]) and ex["signals_used"]
    assert any(not c["eligible"] and c["filter_reason"] for c in ex["candidates"])
    fb = client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
    assert fb.status_code == 200 and fb.json()["recorded"] is True
    diff = fb.json()["diff"]
    assert diff["shopper"]["after"] > diff["shopper"]["before"] and diff["next_ranking_preview"]
    # idempotent
    again = client.post(
        "/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "dismiss"}
    )
    assert again.json()["duplicate"] is True
    # journey shows the order, offer, and response
    j = client.get("/v1/shoppers/shp_demo_ayush/journey").json()
    first = j["orders"][0]
    assert first["decision_id"] == d["decision_id"] and first["outcome"] == "accept"
    assert j["affinity"]
    # accepted offer is capped for the next order
    d2 = client.post("/v1/decide", json=ORDER).json()
    c = {x["offer_id"]: x for x in d2["explanation"]["candidates"]}
    assert c[d["offer"]["offer_id"]]["filter_code"] == "already_converted"


def test_persistence_across_restart(tmp_path: Path) -> None:
    path = str(tmp_path / "p.db")
    s1 = Service(path)
    with TestClient(create_app(s1)) as c:
        d = c.post("/v1/decide", json=ORDER).json()
        c.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
        oid = d["offer"]["offer_id"]
    s2 = Service(path)
    h = s2.engine.state.history("shp_demo_ayush", time.time(), "ticketing")
    assert oid in h.converted and h.affinity.get(f"offer:{oid}", 0) > 0
    assert s2.hydrated["accepts"] >= 1


def test_shopper_lifecycle_and_reset(client: TestClient) -> None:
    new = client.post("/v1/shoppers", json={"name": "Test", "device": "mobile"}).json()
    assert new["segment"] == "new" and new["n_orders"] == 0
    body = {**ORDER, "shopper_id": new["shopper_id"]}
    d = client.post("/v1/decide", json=body).json()
    client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "dismiss"})
    after = client.get(f"/v1/shoppers/{new['shopper_id']}").json()
    assert after["n_orders"] == 1 and after["segment"] == "returning"
    assert any(k.startswith("offer:") for k in after["affinity"])
    assert client.delete(f"/v1/shoppers/{new['shopper_id']}/data").status_code == 200
    reset = client.get(f"/v1/shoppers/{new['shopper_id']}").json()
    assert reset["n_orders"] == 0 and reset["affinity"] == {}
    assert client.get("/v1/shoppers/ghost").status_code == 404


def test_validation_errors(client: TestClient) -> None:
    assert client.post("/v1/decide", json={**ORDER, "shopper_id": "ghost"}).status_code == 404
    assert client.post("/v1/decide", json={**ORDER, "retailer_id": "x"}).status_code == 422
    assert client.post("/v1/decide", json={**ORDER, "policy": "nope"}).status_code == 422
    assert client.post("/v1/decide", json={**ORDER, "items": []}).status_code == 422
    assert (
        client.post("/v1/feedback", json={"decision_id": "dec_x", "outcome": "accept"}).status_code
        == 404
    )
    assert (
        client.post("/v1/feedback", json={"decision_id": "dec_x", "outcome": "weird"}).status_code
        == 422
    )
    assert client.get("/v1/sim/status").json() == {"available": False}
    assert client.post("/v1/sim/crowd", json={"n": 5, "policy": "random"}).status_code == 501


def test_metrics_and_flags(client: TestClient) -> None:
    for _ in range(3):
        d = client.post("/v1/decide", json={**ORDER, "policy": "random"}).json()
        if d["offer"]:
            client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "ignore"})
    s = client.get("/v1/metrics/summary?window=3600").json()
    assert s["n_decisions"] == 3 and 0 <= s["accept_rate"] <= 1 and s["p95_ms"] >= 0
    assert client.get("/v1/metrics/segments?source=web").json()["device"]
    assert client.put("/v1/flags", json={"offer_sequence": True}).json()["offer_sequence"] is True
    assert client.get("/v1/reports/definitely_missing").status_code == 404
    assert client.get("/v1/reports/..%2Fx").status_code in (400, 404)


def test_decide_returns_stage_timings(client: TestClient) -> None:
    r = client.post("/v1/decide", json=ORDER).json()
    t = r["timings_ms"]
    assert set(t) == {"eligibility", "features", "scoring", "selection"}
    assert all(v >= 0 for v in t.values()) and sum(t.values()) <= r["latency_ms"] + 1.0


def test_whatif_is_a_dry_run(client: TestClient) -> None:
    before = client.get("/v1/shoppers/shp_demo_ayush/journey").json()
    w = client.post(
        "/v1/whatif", json={**ORDER, "client_time": {**ORDER["client_time"], "local_hour": 9}}
    )
    assert w.status_code == 200 and w.json()["explanation"]["candidates"]
    after = client.get("/v1/shoppers/shp_demo_ayush/journey").json()
    assert before == after
    # a dry run never opens a feedback slot
    fb = client.post(
        "/v1/feedback", json={"decision_id": w.json()["decision_id"], "outcome": "accept"}
    )
    assert fb.status_code == 404
