"""API contract: documented endpoints exist, examples validate, exported schema is current."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from tme.api import schemas as S
from tme.config import data_dir, repo_root

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

needs_data = pytest.mark.skipif(
    not (data_dir() / "processed" / "personas.json").exists(), reason="run `make data` first"
)

REQUIRED = {
    ("post", "/v1/decide"),
    ("post", "/v1/feedback"),
    ("get", "/v1/stores"),
    ("get", "/v1/stores/{store_id}/products"),
    ("get", "/v1/shoppers"),
    ("post", "/v1/shoppers"),
    ("get", "/v1/shoppers/{shopper_id}"),
    ("get", "/v1/shoppers/{shopper_id}/journey"),
    ("delete", "/v1/shoppers/{shopper_id}/data"),
    ("get", "/v1/offers"),
    ("post", "/v1/sim/crowd"),
    ("post", "/v1/sim/drift"),
    ("post", "/v1/sim/cold-start"),
    ("get", "/v1/metrics/summary"),
    ("get", "/v1/metrics/stream"),
    ("get", "/v1/health"),
}


@needs_data
def test_endpoints_documented() -> None:
    from export_openapi import schema

    paths = schema()["paths"]
    have = {(m, p) for p, ops in paths.items() for m in ops}  # type: ignore[attr-defined]
    assert have >= REQUIRED, REQUIRED - have


def test_examples_validate_against_models() -> None:
    ex = S.DecideRequest.model_config["json_schema_extra"]["examples"][0]  # type: ignore[index]
    req = S.DecideRequest.model_validate(ex)
    assert req.items[0].qty == 2
    S.FeedbackRequest.model_validate({"decision_id": "dec_1", "outcome": "accept"})
    with pytest.raises(ValueError):
        S.FeedbackRequest.model_validate({"decision_id": "dec_1", "outcome": "nope"})
    with pytest.raises(ValueError):
        S.DecideRequest.model_validate({**ex, "items": [{**ex["items"][0], "price": -1}]})


@needs_data
def test_exported_schema_is_current() -> None:
    """web/src/api/openapi.json must be regenerated when the API changes."""
    from export_openapi import schema

    p = repo_root() / "web" / "src" / "api" / "openapi.json"
    assert p.exists(), "run: python backend/scripts/export_openapi.py"
    assert json.loads(p.read_text()) == json.loads(json.dumps(schema())), (
        "openapi.json is stale; run `make openapi`"
    )
