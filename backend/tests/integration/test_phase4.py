from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from tme.api.app import create_app
from tme.api.service import Service
from tme.config import data_dir
from tme.core.creative import ARMS, CreativeBandit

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


def test_contextual_consent_learns_nothing_personal(client: TestClient) -> None:
    svc = client.app.state.service  # type: ignore[attr-defined]
    g = client.post("/v1/shoppers", json={"name": "Anon", "device": "mobile"}).json()["shopper_id"]
    for _ in range(6):
        d = client.post(
            "/v1/decide", json={**BASE, "shopper_id": g, "consent": "contextual"}
        ).json()
        if d["offer"]:
            client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
    h = svc.engine.state.history(g, 1e12, "ticketing")
    assert h.n_orders == 0 and not h.affinity  # no profile was built
    # the same shopper, personalized, does build one
    d = client.post("/v1/decide", json={**BASE, "shopper_id": g}).json()
    client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
    h2 = svc.engine.state.history(g, 1e12, "ticketing")
    assert h2.n_orders >= 1 and h2.affinity


def test_contextual_features_ignore_history(client: TestClient) -> None:
    eng = client.app.state.service.engine  # type: ignore[attr-defined]
    a = client.post("/v1/shoppers", json={"name": "A", "device": "mobile"}).json()["shopper_id"]
    # give "ayush" history by an accepted order, then compare features under contextual consent
    for _ in range(3):
        d = client.post("/v1/decide", json={**BASE, "policy": "popularity"}).json()
        client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
    r1 = client.post("/v1/whatif", json={**BASE, "consent": "contextual", "policy": "logistic"})
    r2 = client.post(
        "/v1/whatif",
        json={**BASE, "shopper_id": a, "consent": "contextual", "policy": "logistic"},
    )
    p1 = {c["offer_id"]: c["p"] for c in r1.json()["explanation"]["candidates"] if c.get("p")}
    p2 = {c["offer_id"]: c["p"] for c in r2.json()["explanation"]["candidates"] if c.get("p")}
    common = set(p1) & set(p2)
    assert common and all(abs(p1[k] - p2[k]) < 1e-9 for k in common)
    assert eng is not None


def test_siloed_learning_does_not_leak_between_retailers(client: TestClient) -> None:
    svc = client.app.state.service  # type: ignore[attr-defined]
    client.put("/v1/flags", json={"network_learning": False})
    d = client.post("/v1/decide", json=BASE).json()
    client.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
    own = svc.engine.pol("lin_ts", "stagepass")
    other = svc.engine.pol("lin_ts", "threadline")
    assert own.n_updates == 1 and other.n_updates == 0
    client.put("/v1/flags", json={"network_learning": True})
    assert svc.engine.pol("lin_ts", "threadline") is svc.engine.policies["lin_ts"]


def test_creative_bandit_finds_the_best_arm_and_is_deterministic() -> None:
    best = ARMS.index(("urgency", "compact"))
    truth = np.full(len(ARMS), 0.05)
    truth[best] = 0.12

    def run(seed: int) -> list[tuple[str, str]]:
        b = CreativeBandit(seed)
        rng = np.random.default_rng(seed)
        picks = []
        for _ in range(4000):
            arm = b.choose("mobile")
            picks.append(arm)
            b.update("mobile", arm, bool(rng.random() < truth[ARMS.index(arm)]))
        return picks

    a, again = run(3), run(3)
    assert a == again
    late = a[-1000:]
    assert late.count(("urgency", "compact")) / len(late) > 0.6


def test_decision_exposes_creative_and_layout(client: TestClient) -> None:
    d = client.post("/v1/decide", json={**BASE, "policy": "popularity"}).json()
    assert d["offer"]["creative"] in ("plain", "urgency", "social")
    assert d["offer"]["layout"] in ("card", "compact", "banner")
    client.put("/v1/flags", json={"creative_optimization": False})
    d2 = client.post("/v1/decide", json={**BASE, "policy": "popularity"}).json()
    if d2["offer"]:
        assert (d2["offer"]["creative"], d2["offer"]["layout"]) == ("plain", "card")
