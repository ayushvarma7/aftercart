"""Rebuild in-memory engine state from SQLite at startup."""

from __future__ import annotations

import dataclasses
import json

from tme.config import Offer
from tme.core.engine import Engine
from tme.storage.db import Database
from tme.storage.modelstore import load_policy


def hydrate(engine: Engine, db: Database) -> dict[str, int]:
    counts = {"orders": 0, "exposures": 0, "accepts": 0, "affinity": 0, "models": 0, "offers": 0}
    for r in db.query("SELECT spec FROM offers WHERE active=1"):
        spec = json.loads(r["spec"])
        spec["tags"] = tuple(spec["tags"])
        spec["verticals"] = tuple(spec["verticals"])
        engine.add_offer(Offer(**spec))
        counts["offers"] += 1
    for r in db.query(
        "SELECT offer_id, outcome, COUNT(*) n FROM feedback WHERE offer_id IS NOT NULL GROUP BY 1, 2"
    ):
        for _ in range(r["n"]):
            engine.quality.record(r["offer_id"], r["outcome"])
    for r in db.query("SELECT shopper_id, vertical, COUNT(*) n FROM orders GROUP BY 1, 2"):
        for _ in range(r["n"]):
            engine.state.record_order(r["shopper_id"], r["vertical"])
        counts["orders"] += r["n"]
    for r in db.query("SELECT shopper_id, offer_id, shown_at FROM exposures ORDER BY shown_at"):
        engine.state.record_exposure(r["shopper_id"], r["offer_id"], r["shown_at"])
        counts["exposures"] += 1
    q = (
        "SELECT d.shopper_id, f.offer_id, f.created_at FROM feedback f"
        " JOIN decisions d USING(decision_id) WHERE f.outcome='accept'"
    )
    for r in db.query(q):
        o = engine.offers.get(r["offer_id"])
        if o:
            engine.state.record_accept(r["shopper_id"], o.id, o.tags, r["created_at"])
            counts["accepts"] += 1
    for r in db.query("SELECT shopper_id, key, value FROM shopper_affinity"):
        engine.state.add_affinity(r["shopper_id"], {r["key"]: r["value"]}, clamp=10.0)
        counts["affinity"] += 1
    for r in db.query("SELECT advertiser_id, day, spent FROM advertiser_budget"):
        engine.ledger.set_spent(r["advertiser_id"], r["day"], r["spent"])
    for p in engine.policies.values():
        counts["models"] += int(load_policy(db, p))
    return counts


def offer_spec(offer: Offer) -> str:
    return json.dumps(dataclasses.asdict(offer))
