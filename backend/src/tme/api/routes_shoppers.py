from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from tme.api import schemas as S
from tme.api.routes_decide import svc

router = APIRouter(prefix="/v1", tags=["catalog"])


@router.get("/stores")
def stores(request: Request) -> list[dict[str, Any]]:
    w = svc(request).world
    return [
        {"id": r.id, "name": r.name, "vertical": r.vertical, "tagline": r.tagline, "theme": r.theme}
        for r in w.retailers.values()
    ]


@router.get("/stores/{store_id}/products")
def products(store_id: str, request: Request) -> list[dict[str, Any]]:
    s = svc(request)
    if store_id not in s.world.retailers:
        raise HTTPException(404, "unknown store")
    return s.catalog.get(store_id, [])


@router.get("/shoppers", response_model=list[S.ShopperOut])
def list_shoppers(request: Request) -> list[S.ShopperOut]:
    s = svc(request)
    rows = s.db.query(
        "SELECT * FROM shoppers WHERE is_demo_user=1 ORDER BY persona_key IS NULL, created_at"
    )
    return [s.shopper_out(r) for r in rows]


@router.post("/shoppers", response_model=S.ShopperOut)
def create_shopper(req: S.ShopperCreate, request: Request) -> S.ShopperOut:
    return svc(request).create_shopper(req)


@router.get("/shoppers/{shopper_id}", response_model=S.ShopperOut)
def get_shopper(shopper_id: str, request: Request) -> S.ShopperOut:
    s = svc(request)
    row = s.shopper_row(shopper_id)
    if not row:
        raise HTTPException(404, "unknown shopper")
    return s.shopper_out(row)


@router.get("/shoppers/{shopper_id}/journey")
def journey(shopper_id: str, request: Request) -> dict[str, Any]:
    s = svc(request)
    if not s.shopper_row(shopper_id):
        raise HTTPException(404, "unknown shopper")
    orders = s.db.query(
        "SELECT o.order_id, o.retailer_id, o.vertical, o.basket_value, o.device, o.local_hour,"
        " o.weekday, o.created_at, o.source, d.decision_id, d.policy, d.chosen_offer_id AS offer_id,"
        " d.p_accept, d.expected_value, d.explore, f.outcome, f.reward"
        " FROM orders o LEFT JOIN decisions d ON d.order_id = o.order_id"
        " LEFT JOIN feedback f ON f.decision_id = d.decision_id"
        " WHERE o.shopper_id=? ORDER BY o.created_at DESC LIMIT 100",
        (shopper_id,),
    )
    for o in orders:
        offer = s.engine.offers.get(o["offer_id"]) if o["offer_id"] else None
        o["offer_title"] = offer.title if offer else None
        o["offer_tags"] = list(offer.tags) if offer else []
        o["retailer_name"] = s.world.retailers[o["retailer_id"]].name
    aff = s.engine.state.history(shopper_id, 0.0, "ticketing").affinity
    mix: dict[str, int] = {}
    for o in orders:
        if o["offer_id"]:
            mix[o["offer_id"]] = mix.get(o["offer_id"], 0) + 1
    return {"orders": orders, "affinity": aff, "offer_mix": mix}


@router.delete("/shoppers/{shopper_id}/data")
def reset_data(shopper_id: str, request: Request, wipe: bool = False) -> dict[str, Any]:
    s = svc(request)
    try:
        s.reset_shopper(shopper_id, restore_persona=not wipe)
    except KeyError as exc:
        raise HTTPException(404, "unknown shopper") from exc
    return {"reset": True, "restored_persona_history": not wipe}


@router.get("/offers")
def offers(request: Request) -> list[dict[str, Any]]:
    from tme.api.service import utc_day
    from tme.measurement.live import offer_stats

    s = svc(request)
    stats = offer_stats(s.db)
    import time

    day = utc_day(time.time())
    out = []
    for o in s.engine.offers.values():
        adv = s.world.advertisers[o.advertiser]
        st = stats.get(o.id, {})
        shown = int(st.get("shown", 0) or 0)
        acc = int(st.get("accepts", 0) or 0)
        out.append(
            {
                "offer_id": o.id,
                "title": o.title,
                "advertiser": adv.name,
                "category": o.category,
                "tags": list(o.tags),
                "payout": o.payout,
                "retailer_share": o.retailer_share,
                "premium": o.premium,
                "verticals": list(o.verticals),
                "icon": o.icon,
                "shown": shown,
                "accepts": acc,
                "accept_rate": (acc / shown) if shown else None,
                "revenue": float(st.get("revenue", 0) or 0),
                "budget": adv.daily_budget,
                "spent_today": s.engine.ledger.spent(adv.id, day),
                "launched_at": o.launched_at or None,
            }
        )
    return out


@router.get("/health")
def health(request: Request) -> dict[str, Any]:
    s = svc(request)
    return {
        "status": "ok",
        "uptime_s": round(__import__("time").time() - s.started, 1),
        "policies": {n: p.version() for n, p in s.engine.policies.items()},
        "hydrated": s.hydrated,
        "sim_available": s.sim is not None,
        "data_source": json.loads(
            (
                __import__("tme.config", fromlist=["data_dir"]).data_dir()
                / "processed"
                / "data_manifest.json"
            ).read_text()
        )["source"]["source"]
        if (
            __import__("tme.config", fromlist=["data_dir"]).data_dir()
            / "processed"
            / "data_manifest.json"
        ).exists()
        else "missing",
    }
