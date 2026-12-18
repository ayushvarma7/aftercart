from __future__ import annotations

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


def decide(c: TestClient, placement: str, sid: str | None = "s1") -> dict:  # type: ignore[type-arg]
    r = c.post("/v1/decide", json={**BASE, "placement": placement, "session_id": sid})
    assert r.status_code == 200, r.text
    out: dict = r.json()  # type: ignore[type-arg]
    return out


def test_each_placement_only_serves_its_own_kind(client: TestClient) -> None:
    kinds = {"cart": "addon", "payment": "perk", "confirmation": "offer", "order_status": "offer"}
    for pl, kind in kinds.items():
        d = decide(client, pl, sid=None)
        assert d["placement"] == pl
        if d["offer"]:
            assert d["offer"]["kind"] == kind, pl


def test_session_shares_order_id_and_never_repeats_an_offer(client: TestClient) -> None:
    seen: set[str] = set()
    order_ids = set()
    for pl in ("cart", "payment", "confirmation", "confirmation", "order_status"):
        d = decide(client, pl)
        order_ids.add(d["order_id"])
        if d["offer"]:
            assert d["offer"]["offer_id"] not in seen
            seen.add(d["offer"]["offer_id"])
    assert len(order_ids) == 1
    f = client.get("/v1/sessions/s1").json()
    assert [x["placement"] for x in f["decisions"]][0] == "cart"
    assert client.get("/v1/sessions/nope").status_code == 404


def test_session_cap_limits_offers(client: TestClient) -> None:
    n = 0
    for _ in range(8):
        if decide(client, "confirmation", sid="cap")["offer"]:
            n += 1
    assert n <= 4  # retailer max_offers_per_session


def test_abandon_feedback_is_recorded_and_raises_guardrail_rate(client: TestClient) -> None:
    svc = client.app.state.service  # type: ignore[attr-defined]
    before = svc.engine.guardrail.rate("stagepass", "payment")
    for i in range(30):
        d = decide(client, "payment", sid=f"ab{i}")
        if d["offer"]:
            r = client.post(
                "/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "abandon"}
            )
            assert r.status_code == 200
    assert svc.engine.guardrail.rate("stagepass", "payment") > before


def test_guardrail_suppresses_a_placement_with_high_abandonment(client: TestClient) -> None:
    g = client.app.state.service.engine.guardrail  # type: ignore[attr-defined]
    for _ in range(200):
        g.record_shown("stagepass", "cart")
        g.record_abandon("stagepass", "cart")
    d = decide(client, "cart", sid=None)
    assert d["offer"] is None
    assert any(c["filter_code"] == "guardrail" for c in d["explanation"]["candidates"])


def test_taking_an_addon_hides_same_category_offers_later_in_the_session(
    client: TestClient,
) -> None:
    for i in range(20):
        sid = f"dup{i}"
        cart = decide(client, "cart", sid=sid)
        if cart["offer"] and cart["offer"]["category"] == "parking":
            client.post(
                "/v1/feedback", json={"decision_id": cart["decision_id"], "outcome": "accept"}
            )
            conf = decide(client, "confirmation", sid=sid)
            assert not conf["offer"] or conf["offer"]["category"] != "parking"
            return
    pytest.skip("no parking add-on was chosen in 20 tries")
