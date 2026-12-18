"""Advertiser and retailer self-serve APIs: campaigns, retailer guardrails, money flow, reload."""

from __future__ import annotations

import dataclasses
import json
import re
import time
import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from tme.api.routes_decide import svc
from tme.api.service import Service, utc_day
from tme.config import PLACEMENTS, Offer, Retailer, config_dir, load_world
from tme.measurement.live import offer_stats
from tme.storage.hydrate import offer_spec

router = APIRouter(prefix="/v1", tags=["partners"])

KIND_PLACEMENTS = {
    "offer": ("confirmation", "order_status"),
    "addon": ("cart",),
    "perk": ("payment",),
}
SLUG = re.compile(r"^[a-z][a-z0-9_]{1,23}$")


class CampaignCreate(BaseModel):
    advertiser_id: str
    title: str = Field(min_length=3, max_length=60)
    body: str = Field(min_length=3, max_length=140)
    cta: str = Field(min_length=2, max_length=24)
    category: str = "streaming"
    kind: Literal["offer", "addon", "perk"] = "offer"
    bid: float = Field(gt=0, le=100)
    daily_budget: float = Field(default=0.0, ge=0, le=5000)
    verticals: list[str] = Field(min_length=1)
    price: float = Field(default=0.0, ge=0, le=500)
    discount: float = Field(default=0.0, ge=0, le=50)
    retailer_share: float = Field(default=0.4, ge=0.1, le=0.7)


class CampaignPatch(BaseModel):
    paused: bool | None = None
    bid: float | None = Field(default=None, gt=0, le=100)
    daily_budget: float | None = Field(default=None, ge=0, le=5000)


class RetailerSettings(BaseModel):
    max_offers_per_session: int = Field(ge=1, le=8)
    max_abandon_rate: float = Field(ge=0.001, le=0.2)
    placements_enabled: list[Literal["cart", "payment", "confirmation", "order_status"]]
    excluded_categories: list[str] = Field(default_factory=list, max_length=20)
    excluded_advertisers: list[str] = Field(default_factory=list, max_length=20)


def _persist_offer(s: Service, o: Offer) -> None:
    s.db.exec(
        "INSERT OR REPLACE INTO offers(offer_id, spec, launched_at, active) VALUES(?,?,?,1)",
        (o.id, offer_spec(o), o.launched_at),
    )


def campaign_row(s: Service, o: Offer, stats: dict[str, dict[str, Any]]) -> dict[str, Any]:
    st = stats.get(o.id, {})
    shown = int(st.get("shown", 0) or 0)
    acc = int(st.get("accepts", 0) or 0)
    adv = s.world.advertisers[o.advertiser]
    day = utc_day(time.time())
    return {
        "offer_id": o.id,
        "title": o.title,
        "body": o.body,
        "cta": o.cta,
        "advertiser_id": o.advertiser,
        "advertiser": adv.name,
        "category": o.category,
        "kind": o.kind,
        "placements": list(o.placements),
        "verticals": list(o.verticals),
        "bid": o.payout,
        "price": o.price,
        "discount": o.discount,
        "daily_budget": o.daily_budget,
        "paused": o.paused,
        "campaign": o.campaign,
        "shown": shown,
        "accepts": acc,
        "accept_rate": (acc / shown) if shown else None,
        "spend": float(st.get("revenue", 0) or 0),
        "spent_today": s.engine.ledger.spent_offer(o.id, day),
        "quality": round(s.engine.quality.quality(o.id), 3),
        "icon": o.icon,
    }


@router.get("/campaigns")
def campaigns(request: Request, only_launched: bool = False) -> list[dict[str, Any]]:
    s = svc(request)
    stats = offer_stats(s.db)
    return [
        campaign_row(s, o, stats)
        for o in s.engine.offers.values()
        if o.campaign or not only_launched
    ]


@router.post("/campaigns")
def create_campaign(body: CampaignCreate, request: Request) -> dict[str, Any]:
    s = svc(request)
    adv = s.world.advertisers.get(body.advertiser_id)
    if adv is None:
        raise HTTPException(422, f"unknown advertiser {body.advertiser_id}")
    if not SLUG.match(body.category):
        raise HTTPException(422, "category must be a lowercase slug")
    bad_v = [v for v in body.verticals if v not in s.world.verticals]
    if bad_v:
        raise HTTPException(422, f"unknown verticals {bad_v}")
    if body.kind == "addon" and body.price <= 0:
        raise HTTPException(422, "an add-on needs a price")
    if body.kind == "perk" and not 0 < body.discount < body.bid:
        raise HTTPException(422, "a perk discount must be positive and smaller than the bid")
    oid = f"cmp_{uuid.uuid4().hex[:8]}"
    offer = Offer(
        id=oid,
        advertiser=adv.id,
        title=body.title,
        body=body.body,
        cta=body.cta,
        category=body.category,
        tags=(body.category, body.kind),
        payout=body.bid,
        retailer_share=body.retailer_share,
        premium=False,
        verticals=tuple(body.verticals),
        competitor_category=None,
        icon=adv.name[:1].upper(),
        placements=KIND_PLACEMENTS[body.kind],
        kind=body.kind,
        price=body.price,
        discount=body.discount,
        daily_budget=body.daily_budget,
        campaign=True,
    )
    s.launch_offer(offer)
    s.sink.event("campaign", {"offer_id": oid, "title": offer.title, "bid": offer.payout})
    return campaign_row(s, offer, {})


@router.patch("/campaigns/{offer_id}")
def patch_campaign(offer_id: str, body: CampaignPatch, request: Request) -> dict[str, Any]:
    s = svc(request)
    o = s.engine.offers.get(offer_id)
    if o is None:
        raise HTTPException(404, "unknown campaign")
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    if "bid" in changes:
        changes["payout"] = changes.pop("bid")
    new = dataclasses.replace(o, **changes)
    s.engine.offers[offer_id] = new
    s.world.offers[offer_id] = new
    _persist_offer(s, new)
    return campaign_row(s, new, offer_stats(s.db))


def _retailer_or_404(s: Service, rid: str) -> Retailer:
    r = s.world.retailers.get(rid)
    if r is None:
        raise HTTPException(404, "unknown retailer")
    return r


def settings_of(r: Retailer) -> dict[str, Any]:
    return {
        "retailer_id": r.id,
        "name": r.name,
        "max_offers_per_session": r.max_offers_per_session,
        "max_abandon_rate": r.max_abandon_rate,
        "placements_enabled": list(r.placements_enabled),
        "excluded_categories": list(r.excluded_categories),
        "excluded_advertisers": list(r.excluded_advertisers),
        "all_placements": list(PLACEMENTS),
    }


@router.get("/retailers/{rid}/settings")
def get_settings(rid: str, request: Request) -> dict[str, Any]:
    s = svc(request)
    return settings_of(_retailer_or_404(s, rid))


@router.put("/retailers/{rid}/settings")
def put_settings(rid: str, body: RetailerSettings, request: Request) -> dict[str, Any]:
    s = svc(request)
    r = _retailer_or_404(s, rid)
    unknown = [a for a in body.excluded_advertisers if a not in s.world.advertisers]
    if unknown:
        raise HTTPException(422, f"unknown advertisers {unknown}")
    new = dataclasses.replace(
        r,
        max_offers_per_session=body.max_offers_per_session,
        max_abandon_rate=body.max_abandon_rate,
        placements_enabled=tuple(body.placements_enabled),
        excluded_categories=tuple(body.excluded_categories),
        excluded_advertisers=tuple(body.excluded_advertisers),
    )
    s.world.retailers[rid] = new
    s.db.exec(
        "INSERT OR REPLACE INTO retailer_settings(retailer_id, spec) VALUES(?,?)",
        (rid, json.dumps(body.model_dump())),
    )
    return settings_of(new)


@router.get("/retailers/{rid}/report")
def retailer_report(rid: str, request: Request) -> dict[str, Any]:
    s = svc(request)
    _retailer_or_404(s, rid)
    rows = s.db.query(
        "SELECT d.placement AS placement, d.chosen_offer_id AS offer_id, COUNT(*) AS shown,"
        " SUM(CASE WHEN f.outcome='accept' THEN 1 ELSE 0 END) AS accepts,"
        " SUM(CASE WHEN f.outcome='abandon' THEN 1 ELSE 0 END) AS abandons,"
        " SUM(COALESCE(f.reward,0)) AS revenue"
        " FROM decisions d JOIN orders o ON o.order_id=d.order_id"
        " LEFT JOIN feedback f ON f.decision_id=d.decision_id"
        " WHERE o.retailer_id=? AND d.chosen_offer_id IS NOT NULL GROUP BY 1, 2",
        (rid,),
    )
    per: dict[str, dict[str, float]] = {
        p: {"shown": 0, "accepts": 0, "abandons": 0, "revenue": 0.0, "retailer_revenue": 0.0}
        for p in PLACEMENTS
    }
    for r in rows:
        o = s.engine.offers.get(r["offer_id"])
        share = _retailer_cut(o, float(r["revenue"] or 0), int(r["accepts"] or 0)) if o else 0.0
        d = per.setdefault(r["placement"] or "confirmation", dict.fromkeys(per["cart"], 0.0))
        d["shown"] += r["shown"]
        d["accepts"] += r["accepts"] or 0
        d["abandons"] += r["abandons"] or 0
        d["revenue"] += float(r["revenue"] or 0)
        d["retailer_revenue"] += share
    g = s.engine.guardrail
    ret = s.world.retailers[rid]
    return {
        "retailer_id": rid,
        "placements": [
            {
                "placement": p,
                **v,
                "enabled": p in ret.placements_enabled,
                "abandon_rate": g.rate(rid, p) if p in ("cart", "payment") else None,
                "guardrail_shown": g.n_shown(rid, p),
                "suppressed": g.suppressed(rid, p, ret.max_abandon_rate),
            }
            for p, v in per.items()
        ],
    }


def _retailer_cut(o: Offer, revenue: float, accepts: int) -> float:
    """Retailer's share of what advertisers paid: payout minus any shopper discount, times share."""
    return max(0.0, revenue - o.discount * accepts) * o.retailer_share


@router.get("/money")
def money_flow(request: Request, retailer_id: str | None = None) -> dict[str, Any]:
    """Who paid whom: advertiser payouts split into shopper discount, retailer share, platform fee."""
    s = svc(request)
    q = (
        "SELECT o.retailer_id AS retailer_id, d.chosen_offer_id AS offer_id,"
        " SUM(CASE WHEN f.outcome='accept' THEN 1 ELSE 0 END) AS accepts,"
        " SUM(COALESCE(f.reward,0)) AS revenue"
        " FROM decisions d JOIN orders o ON o.order_id=d.order_id"
        " JOIN feedback f ON f.decision_id=d.decision_id"
        " WHERE f.outcome='accept'"
        + (" AND o.retailer_id=?" if retailer_id else "")
        + " GROUP BY 1, 2"
    )
    rows = s.db.query(q, (retailer_id,) if retailer_id else ())
    adv_total: dict[str, float] = {}
    retailer_total: dict[str, float] = {}
    shopper = platform = 0.0
    for r in rows:
        o = s.engine.offers.get(r["offer_id"])
        if o is None:
            continue
        rev = float(r["revenue"] or 0)
        disc = min(rev, o.discount * int(r["accepts"] or 0))
        cut = _retailer_cut(o, rev, int(r["accepts"] or 0))
        adv_total[o.advertiser] = adv_total.get(o.advertiser, 0.0) + rev
        retailer_total[r["retailer_id"]] = retailer_total.get(r["retailer_id"], 0.0) + cut
        shopper += disc
        platform += rev - disc - cut
    links: list[dict[str, Any]] = []
    for a, v in adv_total.items():
        links.append(
            {"source": s.world.advertisers[a].name, "target": "Platform", "value": round(v, 2)}
        )
    for rid, v in retailer_total.items():
        links.append(
            {"source": "Platform", "target": s.world.retailers[rid].name, "value": round(v, 2)}
        )
    if shopper:
        links.append(
            {"source": "Platform", "target": "Shoppers (discounts)", "value": round(shopper, 2)}
        )
    links.append({"source": "Platform", "target": "Platform fee", "value": round(platform, 2)})
    return {
        "total": round(sum(adv_total.values()), 2),
        "links": [x for x in links if x["value"] > 0],
    }


@router.post("/admin/reload")
def reload_config(request: Request) -> dict[str, Any]:
    """Re-read config/*.yaml and apply it to the running engine without losing learned state."""
    s = svc(request)
    return s.reload_config(load_world(config_dir()))
