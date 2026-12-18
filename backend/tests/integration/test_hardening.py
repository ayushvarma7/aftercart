"""Hardening: payload limits, rate limits, headers, CORS, strict validation, health, bot filter."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tme.api.app import create_app
from tme.api.hardening import TokenBuckets, cors_origin_regex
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
}


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch, tmp_path) -> TestClient:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("TME_RATE_SHOPPER", "1")
    monkeypatch.setenv("TME_BURST_SHOPPER", "5")
    return TestClient(create_app(db_path=str(tmp_path / "h.db")))


def test_token_bucket_refills() -> None:
    b = TokenBuckets(rate=1.0, burst=2.0)
    assert b.take("a", now=0.0) == 0.0
    assert b.take("a", now=0.0) == 0.0
    assert b.take("a", now=0.0) > 0.0  # empty
    assert b.take("b", now=0.0) == 0.0  # other keys unaffected
    assert b.take("a", now=1.1) == 0.0  # refilled


def test_token_bucket_memory_is_bounded() -> None:
    b = TokenBuckets(rate=1.0, burst=1.0, max_keys=100)
    for i in range(1000):
        b.take(f"k{i}", now=float(i))
    assert len(b._state) <= 101


def test_oversized_body_refused(client: TestClient) -> None:
    r = client.post(
        "/v1/decide", content=b"x" * 70_000, headers={"content-type": "application/json"}
    )
    assert r.status_code == 413


def test_unknown_and_invalid_fields_rejected(client: TestClient) -> None:
    assert client.post("/v1/decide", json={**BASE, "surprise": 1}).status_code == 422
    bad = {**BASE, "items": [{"product_id": "x", "category": "c", "price": -3}]}
    assert client.post("/v1/decide", json=bad).status_code == 422
    many = {**BASE, "items": BASE["items"] * 51}
    assert client.post("/v1/decide", json=many).status_code == 422
    assert (
        client.post(
            "/v1/feedback", json={"decision_id": "d", "outcome": "accept", "x": 1}
        ).status_code
        == 422
    )


def test_per_shopper_rate_limit_returns_429_with_retry_after(client: TestClient) -> None:
    codes = [client.post("/v1/decide", json=BASE).status_code for _ in range(12)]
    assert 429 in codes
    assert codes.index(429) >= 5  # the burst is honoured first
    r = client.post("/v1/decide", json=BASE)
    assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1
    other = client.post("/v1/decide", json={**BASE, "shopper_id": "shp_other"})
    assert other.status_code in (200, 404)  # not rate limited


def test_security_headers_and_request_id(client: TestClient) -> None:
    r = client.get("/healthz")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["x-request-id"]


def test_cors_allows_localhost_only(client: TestClient) -> None:
    ok = client.get("/healthz", headers={"Origin": "http://localhost:5173"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    evil = client.get("/healthz", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in evil.headers


def test_cors_extra_origin_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TME_CORS_ORIGINS", "https://shop.example")
    import re

    assert re.fullmatch(cors_origin_regex(), "https://shop.example")
    assert not re.fullmatch(cors_origin_regex(), "https://shop.example.evil.com")


def test_health_ready_and_metrics(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}
    ready = client.get("/readyz")
    assert ready.status_code == 200 and ready.json()["database"] is True
    client.get("/v1/policies")
    text = client.get("/metrics").text
    assert "tme_http_requests_total" in text and "tme_http_request_seconds_bucket" in text


def test_bot_burst_feedback_is_recorded_but_not_learned(client: TestClient) -> None:
    svc = client.app.state.service  # type: ignore[attr-defined]
    svc._burst = TokenBuckets(
        rate=0.0001, burst=1.0
    )  # second feedback inside the burst window is "bot"
    learned = []
    for _ in range(2):
        d = client.post("/v1/decide", json={**BASE, "shopper_id": "shp_demo_ayush"}).json()
        if not d.get("offer"):
            pytest.skip("no offer shown")
        r = client.post(
            "/v1/feedback", json={"decision_id": d["decision_id"], "outcome": "ignore"}
        ).json()
        learned.append(r["learned"])
    assert learned[0] is True and learned[1] is False
    assert svc.bot_filtered == 1


def test_decide_never_fails_for_any_valid_request(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Property: any schema-valid request gets a well-formed answer, never a 5xx."""
    import os

    from hypothesis import HealthCheck, given, settings
    from hypothesis import strategies as st

    os.environ["TME_RATE_LIMIT"] = "0"
    try:
        c = TestClient(create_app(db_path=str(tmp_path / "p.db")))
    finally:
        os.environ.pop("TME_RATE_LIMIT")
    item = st.fixed_dictionaries(
        {
            "product_id": st.text(min_size=1, max_size=12),
            "category": st.sampled_from(["concert", "shirt", "flight", "laptop", "snack", "odd"]),
            "price": st.floats(0.01, 5000, allow_nan=False),
            "qty": st.integers(1, 99),
        }
    )
    req = st.fixed_dictionaries(
        {
            "shopper_id": st.sampled_from(["shp_demo_ayush", "shp_demo_leo", "shp_new_guest"]),
            "retailer_id": st.sampled_from(
                ["stagepass", "threadline", "farway", "voltcart", "pantrynow"]
            ),
            "items": st.lists(item, min_size=1, max_size=6),
            "device": st.sampled_from(["mobile", "desktop", "tablet"]),
            "client_time": st.fixed_dictionaries(
                {
                    "local_hour": st.integers(0, 23),
                    "weekday": st.integers(0, 6),
                    "time_travel": st.booleans(),
                }
            ),
            "placement": st.sampled_from(["cart", "payment", "confirmation", "order_status"]),
            "consent": st.sampled_from(["full", "contextual"]),
        }
    )

    @settings(max_examples=60, deadline=None, suppress_health_check=list(HealthCheck))
    @given(req)
    def check(body: dict) -> None:  # type: ignore[type-arg]
        r = c.post("/v1/decide", json=body)
        assert r.status_code in (200, 404, 422), r.text  # 404: unknown guest shopper
        if r.status_code == 200:
            d = r.json()
            assert (d["offer"] is None or 0.0 < d["p_accept"] < 1.0) and d["tier"] in (
                "primary",
                "logistic",
                "popularity",
                "prior",
            )
            assert d["latency_ms"] < 500

    check()


def test_drift_endpoint_reports_when_enough_traffic(client: TestClient) -> None:
    r = client.get("/v1/metrics/drift", params={"source": "none"})
    assert r.status_code == 200 and r.json()["ready"] is False
