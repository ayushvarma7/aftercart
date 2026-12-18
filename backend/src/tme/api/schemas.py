"""Pydantic request/response models (the OpenAPI source of truth for the TS client)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Device = Literal["mobile", "desktop", "tablet"]
Outcome = Literal["accept", "ignore", "dismiss", "abandon"]
Placement = Literal["cart", "payment", "confirmation", "order_status"]


class Strict(BaseModel):
    """Requests reject unknown fields so typos fail loudly instead of being ignored."""

    model_config = {"extra": "forbid"}


class Item(Strict):
    product_id: str = Field(min_length=1, max_length=64)
    category: str = Field(min_length=1, max_length=48)
    price: float = Field(gt=0, lt=100_000)
    qty: int = Field(default=1, ge=1, le=99)


class ClientTime(Strict):
    local_hour: int = Field(ge=0, le=23)
    weekday: int = Field(ge=0, le=6)
    time_travel: bool = False


class DecideRequest(Strict):
    shopper_id: str = Field(min_length=1, max_length=64)
    retailer_id: str = Field(min_length=1, max_length=48)
    items: list[Item] = Field(min_length=1, max_length=50)
    device: Device = "desktop"
    client_time: ClientTime
    policy: str | None = Field(default=None, max_length=32)
    placement: Placement = "confirmation"
    session_id: str | None = Field(default=None, max_length=64)
    consent: Literal["full", "contextual"] = "full"

    model_config = {
        "extra": "forbid",
        "json_schema_extra": {
            "examples": [
                {
                    "shopper_id": "shp_demo_ayush",
                    "retailer_id": "stagepass",
                    "items": [
                        {"product_id": "sp_104", "category": "concert", "price": 89.0, "qty": 2}
                    ],
                    "device": "mobile",
                    "client_time": {"local_hour": 20, "weekday": 4, "time_travel": False},
                    "policy": "lin_ts",
                }
            ]
        },
    }


class OfferCard(BaseModel):
    offer_id: str
    title: str
    body: str
    cta: str
    advertiser: str
    icon: str
    payout: float
    retailer_share: float
    category: str
    premium: bool
    kind: str = "offer"
    price: float = 0.0
    discount: float = 0.0
    creative: str = "plain"
    layout: str = "card"


class CandidateOut(BaseModel):
    offer_id: str
    title: str
    payout: float
    eligible: bool
    filter_reason: str | None = None
    filter_code: str | None = None
    p: float | None = None
    std: float | None = None
    ev: float | None = None
    passes_floor: bool | None = None
    rank: int | None = None
    layer_delta: float | None = None
    p_sample: float | None = None
    quality: float | None = None


class Contribution(BaseModel):
    feature: str
    value: float


class Explanation(BaseModel):
    candidates: list[CandidateOut]
    contributions: list[Contribution]
    signals_used: list[str]
    relevance_floor: float
    mode: str


class DecideResponse(BaseModel):
    decision_id: str
    order_id: str
    offer: OfferCard | None
    p_accept: float
    p_std: float
    expected_value: float
    propensity: float
    explore: bool
    fallback_used: bool
    tier: str = "primary"
    policy: str
    policy_version: str
    placement: str = "confirmation"
    session_id: str | None = None
    latency_ms: float
    timings_ms: dict[str, float] = Field(default_factory=dict)
    explanation: Explanation


class FeedbackRequest(Strict):
    decision_id: str = Field(max_length=64)
    outcome: Outcome
    idempotency_key: str | None = Field(default=None, max_length=64)


class FeedbackResponse(BaseModel):
    recorded: bool
    duplicate: bool = False
    learned: bool = True  # false when the decision was no longer pending (late or replayed)
    diff: dict[str, Any] | None = None
    second_offer_decision_id: str | None = None


class ShopperCreate(BaseModel):
    name: str = Field(default="Guest", max_length=40)
    device: Device = "desktop"


class ShopperOut(BaseModel):
    shopper_id: str
    name: str
    persona: str | None
    segment: str
    n_orders: int
    device_pref: str | None
    is_persona: bool
    signals: list[str]
    affinity: dict[str, float]


class FlagsUpdate(BaseModel):
    offer_sequence: bool | None = None
    network_learning: bool | None = None
    creative_optimization: bool | None = None
    per_shopper_layer: bool | None = None
    explainer_detail: Literal["full", "summary"] | None = None


class CrowdRequest(BaseModel):
    n: int = Field(default=200, ge=1, le=20000)
    policy: str = "lin_ts"
    rule_version: str | None = None


class DriftRequest(BaseModel):
    rule_version: str = "rule_v2"


class ColdStartRequest(BaseModel):
    template_offer_id: str = "stream_30"
    title: str = "Cinema Pass, first month free"
    payout: float = Field(default=14.0, gt=0)
    category: str | None = None


class SimJob(BaseModel):
    job_id: str
    status: Literal["running", "done", "error"]
    done: int = 0
    total: int = 0
    policy: str = ""
    message: str = ""
