from __future__ import annotations

import shutil
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import tme.api.routes_partner as rp
from tme.api.app import create_app
from tme.api.service import Service, utc_day
from tme.config import config_dir, data_dir, load_world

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
CAMPAIGN = {
    "advertiser_id": "streambox",
    "title": "Two months of StreamBox free",
    "body": "Stream tonight's encore.",
    "cta": "Claim it",
    "category": "streaming",
    "kind": "offer",
    "bid": 40.0,
    "verticals": ["ticketing"],
}


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(Service(str(tmp_path / "t.db")))) as c:
        yield c


def cand(d: dict, oid: str) -> dict:  # type: ignore[type-arg]
    return next(c for c in d["explanation"]["candidates"] if c["offer_id"] == oid)  # type: ignore[no-any-return]


def test_campaign_launch_is_live_immediately_and_validated(client: TestClient) -> None:
    assert (
        client.post("/v1/campaigns", json={**CAMPAIGN, "advertiser_id": "nobody"}).status_code
        == 422
    )
    assert client.post("/v1/campaigns", json={**CAMPAIGN, "kind": "addon"}).status_code == 422
    perk = {**CAMPAIGN, "kind": "perk", "discount": 60}
    assert client.post("/v1/campaigns", json=perk).status_code == 422
    r = client.post("/v1/campaigns", json=CAMPAIGN)
    assert r.status_code == 200
    oid = r.json()["offer_id"]
    d = client.post("/v1/decide", json={**BASE, "policy": "random"}).json()
    assert cand(d, oid)["eligible"]
    assert any(c["offer_id"] == oid for c in client.get("/v1/campaigns?only_launched=true").json())


def test_pausing_a_campaign_removes_it_from_decisions(client: TestClient) -> None:
    oid = client.post("/v1/campaigns", json=CAMPAIGN).json()["offer_id"]
    client.patch(f"/v1/campaigns/{oid}", json={"paused": True})
    c = cand(client.post("/v1/decide", json={**BASE, "policy": "random"}).json(), oid)
    assert not c["eligible"] and c["filter_code"] == "paused"
    client.patch(f"/v1/campaigns/{oid}", json={"paused": False, "bid": 55.0})
    row = next(c for c in client.get("/v1/campaigns").json() if c["offer_id"] == oid)
    assert row["bid"] == 55.0 and not row["paused"]


def test_campaign_budget_cap_stops_serving(client: TestClient) -> None:
    oid = client.post("/v1/campaigns", json={**CAMPAIGN, "bid": 10.0, "daily_budget": 10.0}).json()[
        "offer_id"
    ]
    svc = client.app.state.service  # type: ignore[attr-defined]
    svc.engine.ledger.book("streambox", utc_day(time.time()), 10.0, oid)
    c = cand(client.post("/v1/decide", json={**BASE, "policy": "random"}).json(), oid)
    assert not c["eligible"] and c["filter_code"] == "budget"


def test_retailer_guardrail_edit_changes_what_shoppers_see(client: TestClient) -> None:
    s = client.get("/v1/retailers/stagepass/settings").json()
    s["placements_enabled"] = ["confirmation"]
    assert client.put("/v1/retailers/stagepass/settings", json=s).status_code == 200
    d = client.post("/v1/decide", json={**BASE, "placement": "cart"}).json()
    assert d["offer"] is None
    assert client.put("/v1/retailers/nope/settings", json=s).status_code == 404
    s["max_offers_per_session"] = 0
    assert client.put("/v1/retailers/stagepass/settings", json=s).status_code == 422


def test_report_and_money_flow_reconcile(client: TestClient) -> None:
    for i in range(40):
        d = client.post("/v1/decide", json={**BASE, "session_id": f"m{i}"}).json()
        if d["offer"]:
            client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
    rep = client.get("/v1/retailers/stagepass/report").json()
    conf = next(p for p in rep["placements"] if p["placement"] == "confirmation")
    assert conf["shown"] > 0 and conf["accepts"] > 0
    m = client.get("/v1/money", params={"retailer_id": "stagepass"}).json()
    paid = sum(x["value"] for x in m["links"] if x["target"] == "Platform")
    out = sum(x["value"] for x in m["links"] if x["source"] == "Platform")
    assert abs(paid - out) <= 0.05 * max(paid, 1)
    assert abs(m["total"] - conf["revenue"]) < 0.05


def test_hot_reload_applies_yaml_changes_and_keeps_learning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = tmp_path / "cfg"
    shutil.copytree(config_dir(), cfg)
    svc = Service(str(tmp_path / "t.db"), world=load_world(cfg))
    with TestClient(create_app(svc)) as c:
        d = c.post("/v1/decide", json={**BASE, "policy": "lin_ts"}).json()
        c.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
        n_before = svc.engine.policies["lin_ts"].n_updates
        flags = (
            (cfg / "flags.yaml")
            .read_text()
            .replace("offer_sequence: false", "offer_sequence: true")
        )
        (cfg / "flags.yaml").write_text(flags)
        off = (cfg / "offers.yaml").read_text().replace("payout: 25.0", "payout: 31.0", 1)
        (cfg / "offers.yaml").write_text(off)
        monkeypatch.setattr(rp, "config_dir", lambda: cfg)
        out = c.post("/v1/admin/reload").json()
        assert out["flags_changed"] is True
        assert out["offers_changed"] == ["stream_30"]
        assert c.get("/v1/flags").json()["offer_sequence"] is True
        assert svc.engine.offers["stream_30"].payout == 31.0
        assert svc.engine.policies["lin_ts"].n_updates == n_before
