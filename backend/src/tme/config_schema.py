"""Pydantic schemas for the YAML configuration, so a bad edit fails at startup with a clear message."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

PLACEMENTS = {"cart", "payment", "confirmation", "order_status"}


class ConfigError(ValueError):
    """Raised with a message naming the file, the entry and the problem."""


class _Row(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)


class RetailerRow(_Row):
    name: str
    vertical: str
    tagline: str = ""
    theme: dict[str, str]
    typical_basket: float = Field(gt=0)
    excluded_categories: list[str] = []
    excluded_advertisers: list[str] = []
    max_offers_per_session: int = Field(default=4, ge=1, le=20)
    placements_enabled: list[str] = sorted(PLACEMENTS)
    max_abandon_rate: float = Field(default=0.02, ge=0, le=1)


class AdvertiserRow(_Row):
    name: str
    daily_budget: float = Field(ge=0)


class OfferRow(_Row):
    advertiser: str
    title: str = Field(min_length=1, max_length=120)
    body: str = Field(max_length=300)
    cta: str = Field(min_length=1, max_length=40)
    category: str
    tags: list[str]
    payout: float = Field(gt=0)
    retailer_share: float = Field(ge=0, le=1)
    premium: bool
    verticals: list[str] = Field(min_length=1)
    competitor_category: str | None = None
    icon: str = "*"
    frequency_cap: int = Field(default=3, ge=1)
    placements: list[str] = ["confirmation", "order_status"]
    kind: str = "offer"
    price: float = Field(default=0.0, ge=0)
    discount: float = Field(default=0.0, ge=0)
    paused: bool = False
    daily_budget: float = Field(default=0.0, ge=0)


def _check(file: str, kind: str, rows: list[Any], model: type[_Row]) -> None:
    seen: set[str] = set()
    for i, raw in enumerate(rows):
        label = raw.get("id", f"#{i}") if isinstance(raw, dict) else f"#{i}"
        try:
            row = model.model_validate(raw)
        except ValidationError as exc:
            problems = "; ".join(
                f"{'.'.join(str(p) for p in e['loc']) or '(row)'}: {e['msg']}" for e in exc.errors()
            )
            raise ConfigError(f"{file}: {kind} '{label}': {problems}") from exc
        rid = row.id
        if rid in seen:
            raise ConfigError(f"{file}: duplicate {kind} id '{rid}'")
        seen.add(rid)
        for plc in getattr(row, "placements", []) + getattr(row, "placements_enabled", []):
            if plc not in PLACEMENTS:
                raise ConfigError(f"{file}: {kind} '{rid}': unknown placement '{plc}'")


def validate(retailers: list[Any], advertisers: list[Any], offers: list[Any]) -> None:
    _check("retailers.yaml", "retailer", retailers, RetailerRow)
    _check("advertisers.yaml", "advertiser", advertisers, AdvertiserRow)
    _check("offers.yaml", "offer", offers, OfferRow)
