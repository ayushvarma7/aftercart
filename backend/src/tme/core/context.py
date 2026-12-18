"""Decision context: what the engine knows about the order and the shopper at decision time."""

from __future__ import annotations

from dataclasses import dataclass, field


def hour_bucket(hour: int) -> str:
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 23:
        return "evening"
    return "night"


@dataclass(frozen=True)
class ShopperHistory:
    """First-party history snapshot for one shopper at one timestamp."""

    n_orders: int = 0
    orders_in_vertical: int = 0
    exposures_7d: dict[str, int] = field(default_factory=dict)  # offer_id -> count
    total_exposures_7d: int = 0
    converted: frozenset[str] = frozenset()  # offers accepted before
    accepted_tags: frozenset[str] = frozenset()
    affinity: dict[str, float] = field(default_factory=dict)  # "offer:<id>" / "tag:<tag>"


@dataclass(frozen=True)
class DecisionContext:
    shopper_id: str
    retailer_id: str
    vertical: str
    basket_value: float
    n_items: int
    categories: tuple[str, ...]
    device: str
    local_hour: int
    weekday: int
    ts: float  # unix seconds (real time for web, replayed time for crowd)
    day: str  # budget day key, e.g. "2026-12-18"
    segment: str  # new | returning
    persona: str | None
    history: ShopperHistory = field(default_factory=ShopperHistory)
    placement: str = "confirmation"
    session_id: str | None = None
    session_shown: frozenset[str] = frozenset()  # offers already shown in this session
    session_accepted_categories: frozenset[str] = frozenset()  # already bought in this session
    consent: str = "full"  # full | contextual (no personal history used or learned)

    @property
    def hour_bucket(self) -> str:
        return hour_bucket(self.local_hour)

    @property
    def weekend(self) -> bool:
        return self.weekday >= 5
