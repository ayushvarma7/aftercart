from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tme.api.app import create_app
from tme.api.service import Service
from tme.config import data_dir
from tme_sim.control import CrowdController

pytestmark = pytest.mark.skipif(
    not (data_dir() / "processed" / "crowd_contexts.parquet").exists(),
    reason="run `make data` first",
)


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    svc = Service(str(tmp_path / "s.db"))
    svc.sim = CrowdController(svc)
    with TestClient(create_app(svc)) as c:
        yield c


def wait(client: TestClient, job_id: str) -> dict:  # type: ignore[type-arg]
    for _ in range(200):
        j = client.get(f"/v1/sim/jobs/{job_id}").json()
        if j["status"] != "running":
            return j
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_crowd_job_feeds_metrics(client: TestClient) -> None:
    assert client.get("/v1/sim/status").json()["available"] is True
    job = client.post("/v1/sim/crowd", json={"n": 150, "policy": "popularity"}).json()
    done = wait(client, job["job_id"])
    assert done["status"] == "done" and done["done"] == 150
    tbl = client.get("/v1/metrics/policies").json()
    assert tbl and tbl[0]["policy"] == "popularity" and tbl[0]["n"] == 150
    curves = client.get("/v1/metrics/curves?bucket=50").json()
    assert curves["series"]["popularity"]["x"]
    assert client.get("/v1/metrics/segments").json()["vertical"]


def test_drift_and_cold_start(client: TestClient) -> None:
    client.post("/v1/sim/drift", json={"rule_version": "rule_v2"})
    assert client.get("/v1/sim/status").json()["rule_version"] == "rule_v2"
    assert client.post("/v1/sim/drift", json={"rule_version": "bogus"}).status_code == 422
    r = client.post("/v1/sim/cold-start", json={"template_offer_id": "stream_30"})
    new_id = r.json()["offer_id"]
    assert new_id in {o["offer_id"] for o in client.get("/v1/offers").json()}
    wait(
        client,
        client.post("/v1/sim/crowd", json={"n": 100, "policy": "popularity"}).json()["job_id"],
    )
    kinds = [e["kind"] for e in client.get("/v1/metrics/events").json()]
    assert kinds == ["drift", "cold_start"]
    cs = client.get(f"/v1/metrics/cold-start/{new_id}").json()
    assert cs["offer_id"] == new_id
    assert client.post("/v1/sim/cold-start", json={"template_offer_id": "nope"}).status_code == 422


def test_reset_clears_crowd_but_keeps_personas(client: TestClient) -> None:
    wait(client, client.post("/v1/sim/crowd", json={"n": 60, "policy": "random"}).json()["job_id"])
    assert client.get("/v1/metrics/summary?window=0").json()["n_decisions"] == 60
    client.post("/v1/sim/reset")
    assert client.get("/v1/metrics/summary?window=0").json()["n_decisions"] == 0
    assert client.get("/v1/shoppers/shp_demo_ayush").json()["n_orders"] > 0
