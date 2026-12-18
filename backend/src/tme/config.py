"""Config-driven world: retailers, advertisers, offers, policies, flags (YAML)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


def repo_root() -> Path:
    env = os.environ.get("TME_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[3]


def config_dir() -> Path:
    return Path(os.environ.get("TME_CONFIG_DIR", repo_root() / "config"))


def data_dir() -> Path:
    return Path(os.environ.get("TME_DATA_DIR", repo_root() / "data"))


PLACEMENTS = ("cart", "payment", "confirmation", "order_status")


@dataclass(frozen=True)
class Retailer:
    id: str
    name: str
    vertical: str
    tagline: str
    theme: dict[str, str]
    typical_basket: float
    excluded_categories: tuple[str, ...]
    excluded_advertisers: tuple[str, ...]
    max_offers_per_session: int = 4
    placements_enabled: tuple[str, ...] = PLACEMENTS
    max_abandon_rate: float = 0.02  # checkout guardrail for cart and payment placements


@dataclass(frozen=True)
class Advertiser:
    id: str
    name: str
    daily_budget: float


@dataclass(frozen=True)
class Offer:
    id: str
    advertiser: str
    title: str
    body: str
    cta: str
    category: str
    tags: tuple[str, ...]
    payout: float
    retailer_share: float
    premium: bool
    verticals: tuple[str, ...]
    competitor_category: str | None
    icon: str
    frequency_cap: int = 3
    placements: tuple[str, ...] = ("confirmation", "order_status")
    kind: str = "offer"  # offer | addon (adds an item to the cart) | perk (discount on this order)
    price: float = 0.0  # addon: price added to the order if accepted
    discount: float = 0.0  # perk: amount taken off the order, funded from the advertiser payout
    launched_at: float = 0.0  # unix seconds; cold-start offers are added at runtime
    paused: bool = False
    daily_budget: float = 0.0  # per-campaign cap on spend per day (0 = advertiser pool only)
    campaign: bool = False  # launched from the Campaign Studio rather than config


@dataclass(frozen=True)
class PolicyCfg:
    name: str
    cls: str
    params: dict[str, Any]


@dataclass
class Flags:
    offer_sequence: bool = False
    per_shopper_layer: bool = True
    explainer_detail: str = "full"
    network_learning: bool = True  # one model shared across retailers vs one per retailer
    creative_optimization: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "offer_sequence": self.offer_sequence,
            "per_shopper_layer": self.per_shopper_layer,
            "explainer_detail": self.explainer_detail,
            "network_learning": self.network_learning,
            "creative_optimization": self.creative_optimization,
        }


@dataclass
class World:
    retailers: dict[str, Retailer]
    advertisers: dict[str, Advertiser]
    offers: dict[str, Offer]
    policies: dict[str, PolicyCfg]
    default_policy: str
    relevance_floor: float
    decision_timeout_ms: float
    eligibility_rules: tuple[str, ...] = ()
    flags: Flags = field(default_factory=Flags)

    @property
    def verticals(self) -> list[str]:
        return sorted({r.vertical for r in self.retailers.values()})

    @property
    def offer_list(self) -> list[Offer]:
        return list(self.offers.values())

    def retailer_for_vertical(self, vertical: str) -> Retailer:
        for r in self.retailers.values():
            if r.vertical == vertical:
                return r
        raise KeyError(vertical)


def _load(path: Path) -> dict[str, Any]:
    try:
        with path.open() as f:
            data = yaml.safe_load(f)
    except FileNotFoundError as exc:
        raise ConfigError(f"{path.name}: file not found in {path.parent}") from exc
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path.name}: invalid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name}: must contain a mapping at the top level")
    return data


from tme.config_schema import ConfigError  # noqa: E402
from tme.config_schema import validate as validate_rows  # noqa: E402


def load_world(cfg: Path | None = None) -> World:
    cfg = cfg or config_dir()
    r = _load(cfg / "retailers.yaml")["retailers"]
    a = _load(cfg / "advertisers.yaml")["advertisers"]
    o = _load(cfg / "offers.yaml")["offers"]
    p = _load(cfg / "policies.yaml")
    fl = _load(cfg / "flags.yaml")
    validate_rows(r, a, o)
    for key in ("default_policy", "relevance_floor", "decision_timeout_ms", "policies"):
        if key not in p:
            raise ConfigError(f"policies.yaml: missing required key '{key}'")
    if p["default_policy"] not in p["policies"]:
        raise ConfigError(f"policies.yaml: default_policy '{p['default_policy']}' is not defined")
    try:
        Flags(**fl)
    except TypeError as exc:
        raise ConfigError(f"flags.yaml: {exc}") from exc

    retailers = {
        x["id"]: Retailer(
            id=x["id"],
            name=x["name"],
            vertical=x["vertical"],
            tagline=x.get("tagline", ""),
            theme=dict(x["theme"]),
            typical_basket=float(x["typical_basket"]),
            excluded_categories=tuple(x.get("excluded_categories", [])),
            excluded_advertisers=tuple(x.get("excluded_advertisers", [])),
            max_offers_per_session=int(x.get("max_offers_per_session", 4)),
            placements_enabled=tuple(x.get("placements_enabled", PLACEMENTS)),
            max_abandon_rate=float(x.get("max_abandon_rate", 0.02)),
        )
        for x in r
    }
    advertisers = {x["id"]: Advertiser(x["id"], x["name"], float(x["daily_budget"])) for x in a}
    offers: dict[str, Offer] = {}
    for x in o:
        if x["advertiser"] not in advertisers:
            raise ConfigError(
                f"offers.yaml: offer '{x['id']}' references unknown advertiser '{x['advertiser']}'"
            )
        offers[x["id"]] = Offer(
            id=x["id"],
            advertiser=x["advertiser"],
            title=x["title"],
            body=x["body"],
            cta=x["cta"],
            category=x["category"],
            tags=tuple(x["tags"]),
            payout=float(x["payout"]),
            retailer_share=float(x["retailer_share"]),
            premium=bool(x["premium"]),
            verticals=tuple(x["verticals"]),
            competitor_category=x.get("competitor_category"),
            icon=x.get("icon", "*"),
            frequency_cap=int(x.get("frequency_cap", 3)),
            placements=tuple(x.get("placements", ["confirmation", "order_status"])),
            kind=str(x.get("kind", "offer")),
            price=float(x.get("price", 0.0)),
            discount=float(x.get("discount", 0.0)),
            paused=bool(x.get("paused", False)),
            daily_budget=float(x.get("daily_budget", 0.0)),
        )
    policies = {
        k: PolicyCfg(k, v["class"], dict(v.get("params", {}))) for k, v in p["policies"].items()
    }
    return World(
        retailers=retailers,
        advertisers=advertisers,
        offers=offers,
        policies=policies,
        default_policy=p["default_policy"],
        relevance_floor=float(p["relevance_floor"]),
        decision_timeout_ms=float(p["decision_timeout_ms"]),
        eligibility_rules=tuple(p.get("eligibility_rules", ())),
        flags=Flags(**fl),
    )
