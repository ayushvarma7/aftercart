"""Feature vector for a (context, offer) pair. Fixed vocabulary built from config."""

from __future__ import annotations

import hashlib
import math
import threading

import numpy as np
from numpy.typing import NDArray

from tme.config import Offer, World
from tme.core.context import DecisionContext

Vec = NDArray[np.float64]

DEVICES = ("mobile", "desktop", "tablet")
BUCKETS = ("morning", "afternoon", "evening", "night")
SEGMENTS = ("new", "returning")
PERSONAS = ("student", "family", "business_traveler", "concertgoer", "bargain_hunter", "none")
BANDS = ("low", "mid", "high")
PLACEMENTS = ("cart", "payment", "confirmation", "order_status")
KINDS = ("offer", "addon", "perk")
SPARE_OFFER_SLOTS = 8  # for offers launched at runtime (cold start)


def price_band(ratio: float) -> str:
    return "low" if ratio < 0.7 else ("high" if ratio > 1.3 else "mid")


class FeatureSpace:
    def __init__(self, world: World) -> None:
        self._lock = threading.Lock()
        verticals = world.verticals
        cats = sorted({o.category for o in world.offer_list})
        tags = sorted({t for o in world.offer_list for t in o.tags})
        names: list[str] = [
            "bias",
            "logb",
            "logratio",
            "exp7_offer",
            "exp7_total",
            "converted_offer",
        ]
        names += ["sibling_accepted", "log_orders_vertical", "weekend", "premium", "logpay"]
        names += [f"v={v}" for v in verticals]
        names += [f"dev={d}" for d in DEVICES]
        names += [f"hb={b}" for b in BUCKETS]
        names += [f"seg={s}" for s in SEGMENTS]
        names += [f"persona={p}" for p in PERSONAS]
        names += [f"oc={c}" for c in cats]
        names += [f"tag={t}" for t in tags]
        names += [f"pl={p}" for p in PLACEMENTS] + [f"kind={k}" for k in KINDS]
        names += ["addon_price_ratio", "perk_discount_ratio"]
        names += [f"pl={p}|oc={c}" for p in PLACEMENTS for c in cats]
        names += [f"pl={p}|dev={d}" for p in PLACEMENTS for d in DEVICES]
        names += [f"oid={o.id}" for o in world.offer_list]
        names += [f"oid=_new{i}" for i in range(SPARE_OFFER_SLOTS)]
        for v in verticals:
            names += [f"v={v}|oc={c}" for c in cats]
        for b in BUCKETS:
            names += [f"hb={b}|oc={c}" for c in cats]
        for d in DEVICES:
            names += [f"dev={d}|oc={c}" for c in cats]
        for s in SEGMENTS:
            names += [f"seg={s}|oc={c}" for c in cats]
            names += [f"seg={s}|tag={t}" for t in tags]
        for p in PERSONAS:
            names += [f"persona={p}|oc={c}" for c in cats]
        names += ["weekend|oc=" + c for c in cats]
        names += [f"band={b}|premium" for b in BANDS]
        names += [f"v={v}|hb={b}|oc=rideshare" for v in verticals for b in BUCKETS]
        names += [f"v={v}|hb={b}|oc=parking" for v in verticals for b in BUCKETS]
        names += [f"v={v}|oc=insurance|weekend" for v in verticals]
        self.names: list[str] = names
        self.index: dict[str, int] = {n: i for i, n in enumerate(names)}
        self.dim = len(names)
        self.schema_hash = hashlib.sha256("|".join(names).encode()).hexdigest()[:16]
        self._spare_used = 0
        self._oid_alias: dict[str, str] = {}
        self._typical = {r.vertical: r.typical_basket for r in world.retailers.values()}
        self._tag_cache: dict[str, tuple[int, ...]] = {}

    # ---- cold start: runtime offers borrow a spare id slot
    def register_offer(self, offer_id: str) -> str:
        with self._lock:
            if f"oid={offer_id}" in self.index:
                return offer_id
            if offer_id in self._oid_alias:
                return self._oid_alias[offer_id]
            if self._spare_used >= SPARE_OFFER_SLOTS:
                raise RuntimeError("no spare offer slots left")
            slot = f"_new{self._spare_used}"
            self._spare_used += 1
            self._oid_alias[offer_id] = slot
            return slot

    def _oid_name(self, offer_id: str) -> str | None:
        if f"oid={offer_id}" in self.index:
            return f"oid={offer_id}"
        alias = self._oid_alias.get(offer_id)
        return f"oid={alias}" if alias else None

    def active(self, ctx: DecisionContext, offer: Offer) -> dict[str, float]:
        h = ctx.history
        v = ctx.vertical
        hb = ctx.hour_bucket
        dev = ctx.device
        seg = ctx.segment
        persona = ctx.persona or "none"
        typical = self._typical.get(v, 100.0)
        ratio = max(ctx.basket_value, 1.0) / typical
        band = price_band(ratio)
        oc = offer.category
        f: dict[str, float] = {
            "bias": 1.0,
            "logb": math.log1p(ctx.basket_value) / 6.0,
            "logratio": math.log(ratio),
            "exp7_offer": float(h.exposures_7d.get(offer.id, 0)),
            "exp7_total": min(h.total_exposures_7d, 10) / 5.0,
            "converted_offer": 1.0 if offer.id in h.converted else 0.0,
            "sibling_accepted": 1.0 if (set(offer.tags) & h.accepted_tags) else 0.0,
            "log_orders_vertical": math.log1p(h.orders_in_vertical),
            "weekend": 1.0 if ctx.weekend else 0.0,
            "premium": 1.0 if offer.premium else 0.0,
            "logpay": math.log(offer.payout) / 3.0,
            f"v={v}": 1.0,
            f"dev={dev}": 1.0,
            f"hb={hb}": 1.0,
            f"seg={seg}": 1.0,
            f"persona={persona}": 1.0,
            f"oc={oc}": 1.0,
            f"v={v}|oc={oc}": 1.0,
            f"hb={hb}|oc={oc}": 1.0,
            f"dev={dev}|oc={oc}": 1.0,
            f"seg={seg}|oc={oc}": 1.0,
            f"persona={persona}|oc={oc}": 1.0,
            f"v={v}|hb={hb}|oc=rideshare": 1.0 if oc == "rideshare" else 0.0,
            f"v={v}|hb={hb}|oc=parking": 1.0 if oc == "parking" else 0.0,
            f"v={v}|oc=insurance|weekend": 1.0 if (oc == "insurance" and ctx.weekend) else 0.0,
        }
        if ctx.weekend:
            f[f"weekend|oc={oc}"] = 1.0
        if offer.premium:
            f[f"band={band}|premium"] = 1.0
        for t in offer.tags:
            f[f"tag={t}"] = 1.0
            f[f"seg={seg}|tag={t}"] = 1.0
        pl = ctx.placement
        f[f"pl={pl}"] = 1.0
        f[f"kind={offer.kind}"] = 1.0
        f[f"pl={pl}|oc={oc}"] = 1.0
        f[f"pl={pl}|dev={dev}"] = 1.0
        if offer.kind == "addon":
            f["addon_price_ratio"] = offer.price / max(ctx.basket_value, 1.0)
        if offer.kind == "perk":
            f["perk_discount_ratio"] = offer.discount / max(ctx.basket_value, 1.0) * 10.0
        oid = self._oid_name(offer.id)
        if oid:
            f[oid] = 1.0
        return f

    def encode(self, ctx: DecisionContext, offer: Offer) -> Vec:
        x = np.zeros(self.dim)
        for k, val in self.active(ctx, offer).items():
            i = self.index.get(k)
            if i is not None and val != 0.0:
                x[i] = val
        return x

    def encode_many(self, ctx: DecisionContext, offers: list[Offer]) -> Vec:
        if not offers:
            return np.zeros((0, self.dim))
        return np.vstack([self.encode(ctx, o) for o in offers])


_PRETTY = {
    "v": "vertical",
    "dev": "device",
    "hb": "time",
    "seg": "shopper",
    "oc": "offer",
    "oid": "offer",
}


def pretty_feature(name: str, value: float = 1.0) -> str:
    """Readable label for a feature name, e.g. 'v=ticketing|oc=parking' -> 'ticketing x parking'."""
    if "|" in name:
        parts = [p.split("=", 1)[1] if "=" in p else p for p in name.split("|")]
        return " × ".join(parts)
    if "=" in name:
        k, val = name.split("=", 1)
        return f"{_PRETTY.get(k, k)}={val}"
    if name in ("exp7_offer",):
        return f"shown {int(value)}× this week"
    return name.replace("_", " ")
