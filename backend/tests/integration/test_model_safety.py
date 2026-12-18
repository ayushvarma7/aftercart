from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from tme.api.app import create_app
from tme.api.service import Service
from tme.config import data_dir
from tme.policies.gbm import GbmPolicy
from tme.policies.logistic import LogisticPolicy

pytestmark = pytest.mark.skipif(
    not (data_dir() / "models" / "gbm.joblib").exists(), reason="run `make train train-gbm`"
)
MODELS = data_dir() / "models"
BASE = {
    "shopper_id": "shp_demo_ayush",
    "retailer_id": "stagepass",
    "items": [{"product_id": "sp_104", "category": "concert", "price": 89.0, "qty": 2}],
    "device": "mobile",
    "client_time": {"local_hour": 20, "weekday": 4, "time_travel": False},
}


def schema() -> str:
    return Service(":memory:").engine.features.schema_hash


def test_artifacts_load_with_matching_schema() -> None:
    sch = schema()
    assert GbmPolicy(schema=sch).ready
    assert LogisticPolicy(schema=sch).ready


def test_schema_mismatch_is_refused_not_served() -> None:
    assert not GbmPolicy(schema="deadbeef").ready
    assert "schema" in (GbmPolicy(schema="deadbeef").load_error or "")
    assert not LogisticPolicy(schema="deadbeef").ready


def test_tampered_gbm_artifact_fails_checksum(tmp_path: Path) -> None:
    for f in ("gbm.joblib", "gbm.json"):
        shutil.copy(MODELS / f, tmp_path / f)
    (tmp_path / "gbm.joblib").write_bytes((tmp_path / "gbm.joblib").read_bytes()[:-50] + b"x" * 50)
    p = GbmPolicy(path=str(tmp_path / "gbm.joblib"))
    assert not p.ready and "checksum" in (p.load_error or "")


def test_missing_gbm_artifact_is_a_load_error_not_a_crash(tmp_path: Path) -> None:
    p = GbmPolicy(path=str(tmp_path / "nope.joblib"))
    assert not p.ready and p.load_error


def test_corrupt_lr_file_is_refused(tmp_path: Path) -> None:
    f = tmp_path / "lr.json"
    d = json.loads((MODELS / "lr.json").read_text())
    d["w"][3] = d["w"][3] + 1.0  # silent tamper: checksum no longer matches
    f.write_text(json.dumps(d))
    p = LogisticPolicy(path=str(f), dim=len(d["w"]))
    assert not p.ready and "checksum" in (p.load_error or "")
    f.write_text("{not json")
    assert not LogisticPolicy(path=str(f), dim=5).ready


def test_gbm_serves_calibrated_probabilities(tmp_path: Path) -> None:
    with TestClient(create_app(Service(str(tmp_path / "t.db")))) as c:
        d = c.post("/v1/decide", json={**BASE, "policy": "gbm"}).json()
        assert d["tier"] == "primary"
        ps = [x["p"] for x in d["explanation"]["candidates"] if x.get("p") is not None]
        assert ps and all(0 < p < 1 for p in ps)


def test_service_with_broken_models_still_decides(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("tme.policies.logistic.default_model_path", lambda: tmp_path / "none.json")
    monkeypatch.setattr(
        "tme.policies.gbm.default_paths", lambda: (tmp_path / "x.joblib", tmp_path / "x.json")
    )
    with TestClient(create_app(Service(str(tmp_path / "t.db")))) as c:
        d = c.post("/v1/decide", json={**BASE, "policy": "gbm"})
        assert d.status_code == 200
        assert d.json()["tier"] in ("popularity", "static")


def test_bandit_state_survives_a_restart(tmp_path: Path) -> None:
    db = str(tmp_path / "t.db")
    s1 = Service(db)
    with TestClient(create_app(s1)) as c:
        for _ in range(5):
            d = c.post("/v1/decide", json={**BASE, "policy": "lin_ts"}).json()
            c.post("/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "accept"})
        n = s1.engine.policies["lin_ts"].n_updates
        assert n >= 5
        probe = s1.engine.policies["lin_ts"].state_dict()
    s2 = Service(db)  # restart from the same database
    assert s2.engine.policies["lin_ts"].n_updates == n
    after = s2.engine.policies["lin_ts"].state_dict()
    for k, v in probe.items():
        if isinstance(v, np.ndarray):
            assert np.allclose(v, after[k])
