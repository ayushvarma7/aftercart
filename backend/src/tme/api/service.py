"""Service layer: engine + SQLite persistence + shoppers. Routes stay thin."""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import pandas as pd

from tme.api import schemas as S
from tme.api.hardening import TokenBuckets
from tme.config import Offer, World, data_dir, load_world
from tme.core.engine import Decision, Engine
from tme.core.features import FeatureSpace
from tme.policies.registry import build_policies
from tme.storage.db import Database, SqliteSink
from tme.storage.hydrate import hydrate, offer_spec
from tme.storage.modelstore import save_policy

CHECKPOINT_EVERY = 25


class SimController(Protocol):
    """Implemented outside the service package (composition root) so ``tme`` never imports
    the simulator or its hidden rule."""

    def start_crowd(self, n: int, policy: str, rule_version: str | None) -> dict[str, Any]: ...
    def job(self, job_id: str) -> dict[str, Any] | None: ...
    def set_rule(self, rule_version: str) -> dict[str, Any]: ...
    def launch_offer(self, req: dict[str, Any]) -> dict[str, Any]: ...
    def reset(self) -> dict[str, Any]: ...
    def status(self) -> dict[str, Any]: ...


def utc_day(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts, dt.UTC).strftime("%Y-%m-%d")


class Service:
    def __init__(self, db_path: str = ":memory:", world: World | None = None) -> None:
        self.world = world or load_world()
        self._burst = TokenBuckets(2.0, 20.0)
        self._shopper_cache: dict[str, dict[str, Any]] = {}
        self.bot_filtered = 0
        self.checkpoint_failures = 0
        self.db = Database(db_path)
        self.sink = SqliteSink(self.db)
        fs = FeatureSpace(self.world)
        policies = build_policies(self.world, fs.dim, fs.schema_hash)
        self.engine = Engine(self.world, policies, features=fs, sink=self.sink)
        self.hydrated = hydrate(self.engine, self.db)
        self._apply_retailer_overrides()
        self.catalog = self._load_catalog()
        self.personas = self._load_personas()
        self._seed_personas()
        self.sim: SimController | None = None
        self.started = time.time()
        self._since_ckpt: dict[str, int] = {}

    # ------------------------------------------------------------ catalog / personas
    def _load_catalog(self) -> dict[str, list[dict[str, Any]]]:
        out: dict[str, list[dict[str, Any]]] = {}
        for rid in self.world.retailers:
            p = data_dir() / "processed" / f"catalog_{rid}.parquet"
            out[rid] = (
                [{str(k): v for k, v in r.items()} for r in pd.read_parquet(p).to_dict("records")]
                if p.exists()
                else []
            )
        return out

    def _load_personas(self) -> list[dict[str, Any]]:
        p = data_dir() / "processed" / "personas.json"
        return json.loads(Path(p).read_text()) if p.exists() else []

    def _seed_personas(self) -> None:
        for p in self.personas:
            if self.db.one("SELECT 1 FROM shoppers WHERE shopper_id=?", (p["shopper_id"],)):
                continue
            self._create_persona(p)

    def _create_persona(self, p: dict[str, Any]) -> None:
        now = time.time()
        self.db.exec(
            "INSERT OR REPLACE INTO shoppers(shopper_id, name, persona, segment, is_demo_user,"
            " created_at, device_pref, persona_key) VALUES(?,?,?,?,1,?,?,?)",
            (p["shopper_id"], p["name"], p["persona"], p["segment"], now, p["device"], p["id"]),
        )
        for i, h in enumerate(p["history"]):
            ts = now - h["days_ago"] * 86400.0
            r = self.world.retailer_for_vertical(h["vertical"])
            self.sink.log_order(
                {
                    "order_id": f"ord_seed_{p['id']}_{i}",
                    "shopper_id": p["shopper_id"],
                    "retailer_id": r.id,
                    "vertical": h["vertical"],
                    "basket_value": h["basket_value"],
                    "n_items": 2,
                    "item_categories": [],
                    "device": h["device"],
                    "local_hour": h["local_hour"],
                    "weekday": h["weekday"],
                    "ts": ts,
                    "segment": "returning",
                    "source": "seed",
                }
            )
            self.engine.state.record_order(p["shopper_id"], h["vertical"])

    # ------------------------------------------------------------ shoppers
    def shopper_row(self, shopper_id: str) -> dict[str, Any] | None:
        """Shopper profile. If the database is unreachable, serve the last known copy so
        checkout keeps working (profiles are small and change rarely)."""
        try:
            row = self.db.one("SELECT * FROM shoppers WHERE shopper_id=?", (shopper_id,))
        except sqlite3.Error:
            return self._shopper_cache.get(shopper_id)
        if row:
            self._shopper_cache[shopper_id] = row
        else:
            self._shopper_cache.pop(shopper_id, None)
        return row

    def shopper_out(self, row: dict[str, Any]) -> S.ShopperOut:
        sid = row["shopper_id"]
        hist = self.engine.state.history(sid, time.time(), "ticketing")
        sig = [
            f"{hist.n_orders} order(s) on file",
            "new shopper" if hist.n_orders == 0 else "returning shopper",
        ]
        if row["persona"]:
            sig.append(f"persona: {row['persona'].replace('_', ' ')}")
        if hist.total_exposures_7d:
            sig.append(f"{hist.total_exposures_7d} offer(s) shown this week")
        return S.ShopperOut(
            shopper_id=sid,
            name=row["name"],
            persona=row["persona"],
            segment="new" if hist.n_orders == 0 else "returning",
            n_orders=hist.n_orders,
            device_pref=row["device_pref"],
            is_persona=bool(row["persona_key"]),
            signals=sig,
            affinity={k: round(v, 3) for k, v in hist.affinity.items()},
        )

    def create_shopper(self, req: S.ShopperCreate) -> S.ShopperOut:
        sid = f"shp_{uuid.uuid4().hex[:10]}"
        self.db.exec(
            "INSERT INTO shoppers(shopper_id, name, persona, segment, is_demo_user, created_at,"
            " device_pref) VALUES(?,?,?,?,1,?,?)",
            (sid, req.name, None, "new", time.time(), req.device),
        )
        row = self.shopper_row(sid)
        assert row
        return self.shopper_out(row)

    def reset_shopper(self, shopper_id: str, restore_persona: bool = True) -> None:
        row = self.shopper_row(shopper_id)
        if not row:
            raise KeyError(shopper_id)
        self.db.execmany(
            [
                (
                    "DELETE FROM feedback WHERE decision_id IN (SELECT decision_id FROM decisions"
                    " WHERE shopper_id=?)",
                    (shopper_id,),
                ),
                ("DELETE FROM decisions WHERE shopper_id=?", (shopper_id,)),
                ("DELETE FROM orders WHERE shopper_id=?", (shopper_id,)),
                ("DELETE FROM exposures WHERE shopper_id=?", (shopper_id,)),
                ("DELETE FROM shopper_affinity WHERE shopper_id=?", (shopper_id,)),
            ]
        )
        self.engine.state.reset(shopper_id)
        if restore_persona and row["persona_key"]:
            p = next((x for x in self.personas if x["id"] == row["persona_key"]), None)
            if p:
                self._create_persona(p)

    # ------------------------------------------------------------ decide / feedback
    def offer_card(self, o: Offer, creative: str = "plain", layout: str = "card") -> S.OfferCard:
        adv = self.world.advertisers[o.advertiser]
        return S.OfferCard(
            offer_id=o.id,
            title=o.title,
            body=o.body,
            cta=f"{o.cta}",
            advertiser=f"{adv.name} (fictional)",
            icon=o.icon,
            payout=o.payout,
            retailer_share=o.retailer_share,
            category=o.category,
            premium=o.premium,
            kind=o.kind,
            price=o.price,
            discount=o.discount,
            creative=creative,
            layout=layout,
        )

    def decide(self, req: S.DecideRequest, *, commit: bool = True) -> S.DecideResponse:
        row = self.shopper_row(req.shopper_id)
        if not row:
            raise KeyError(req.shopper_id)
        if req.retailer_id not in self.world.retailers:
            raise ValueError(f"unknown retailer {req.retailer_id}")
        policy = req.policy or self.world.default_policy
        if policy not in self.engine.policies:
            raise ValueError(f"unknown policy {policy}")
        now = time.time()
        basket = sum(i.price * i.qty for i in req.items)
        ctx = self.engine.build_context(
            shopper_id=req.shopper_id,
            retailer_id=req.retailer_id,
            basket_value=basket,
            n_items=sum(i.qty for i in req.items),
            categories=tuple(sorted({i.category for i in req.items})),
            device=req.device,
            local_hour=req.client_time.local_hour,
            weekday=req.client_time.weekday,
            ts=now,
            day=utc_day(now),
            persona=row["persona"],
            placement=req.placement,
            session_id=req.session_id,
            consent=req.consent,
        )
        d = self.engine.decide(
            ctx,
            policy,
            timeout_ms=self.world.decision_timeout_ms,
            rng=np.random.default_rng(),
            commit=commit,
        )
        return self.to_response(d)

    def to_response(self, d: Decision) -> S.DecideResponse:
        cands: list[S.CandidateOut] = []
        for c in d.candidates:
            o = self.engine.offers[c.offer_id]
            dd = c.to_dict()
            cands.append(
                S.CandidateOut(
                    offer_id=c.offer_id,
                    title=o.title,
                    payout=o.payout,
                    eligible=c.eligible,
                    filter_reason=dd.get("filter_reason"),
                    filter_code=dd.get("filter_code"),
                    p=dd.get("p"),
                    std=dd.get("std"),
                    ev=dd.get("ev"),
                    passes_floor=dd.get("passes_floor"),
                    rank=dd.get("rank"),
                    layer_delta=dd.get("layer_delta"),
                    p_sample=dd.get("p_sample"),
                    quality=dd.get("quality"),
                )
            )
        cands.sort(key=lambda c: (not c.eligible, c.rank or 999))
        return S.DecideResponse(
            decision_id=d.decision_id,
            order_id=d.order_id,
            offer=self.offer_card(d.offer, d.creative, d.layout) if d.offer else None,
            p_accept=round(d.p_accept, 4),
            p_std=round(d.p_std, 4),
            expected_value=round(d.expected_value, 4),
            propensity=round(d.propensity, 4),
            explore=d.explore,
            fallback_used=d.fallback_used,
            tier=d.tier,
            policy=d.policy,
            policy_version=d.policy_version,
            placement=d.ctx.placement,
            session_id=d.ctx.session_id,
            latency_ms=round(d.latency_ms, 3),
            timings_ms=d.timings_ms,
            explanation=S.Explanation(
                candidates=cands,
                contributions=[
                    S.Contribution(feature=str(c["feature"]), value=float(c["value"]))
                    for c in d.contributions
                ],
                signals_used=d.signals,
                relevance_floor=self.world.relevance_floor,
                mode=("fallback" if d.fallback_used else ("explore" if d.explore else "exploit")),
            ),
        )

    ATTRIBUTION_WINDOW_S = 1800.0

    def readiness(self) -> dict[str, Any]:
        """Dependency checks for /readyz. Not ready means: do not route traffic here."""
        try:
            self.db.one("SELECT 1 AS ok")
            db_ok = True
        except Exception:
            db_ok = False
        models = {
            n: getattr(p, "load_error", None) is None
            for n, p in self.engine.policies.items()
            if hasattr(p, "load_error")
        }
        usable = [
            n for n, p in self.engine.policies.items() if getattr(p, "load_error", None) is None
        ]
        return {
            "ready": db_ok and bool(usable),
            "database": db_ok,
            "log_backlog": len(self.db.pending),
            "models": models,
            "open_breakers": [n for n, b in self.engine.breakers.items() if (b.state == "open")],
        }

    def prometheus(self) -> str:
        e = self.engine
        lines = [
            "# TYPE tme_decisions_total counter",
            f"tme_decisions_total {(self.db.one('SELECT COUNT(*) AS c FROM decisions') or {'c': 0})['c']}",
            "# TYPE tme_bot_filtered_total counter",
            f"tme_bot_filtered_total {self.bot_filtered}",
            "# TYPE tme_log_backlog gauge",
            f"tme_log_backlog {len(self.db.pending)}",
            "# TYPE tme_log_deferred_total counter",
            f"tme_log_deferred_total {self.db.deferred_total}",
            "# TYPE tme_log_dropped_total counter",
            f"tme_log_dropped_total {self.db.dropped_total}",
            "# TYPE tme_breaker_open gauge",
        ]
        for n, b in e.breakers.items():
            lines.append(f'tme_breaker_open{{policy="{n}"}} {int(b.state == "open")}')
        return "\n".join(lines) + "\n"

    def _safe_one(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        """A read on the feedback path; an unreachable database reads as "not found" so the
        in-memory state still decides (the outcome is logged once the database is back)."""
        try:
            return self.db.one(sql, params)
        except sqlite3.Error:
            return None

    def feedback(self, req: S.FeedbackRequest) -> S.FeedbackResponse:
        if req.idempotency_key:
            row = self._safe_one(
                "SELECT response FROM idempotency WHERE key=?", (req.idempotency_key,)
            )
            if row:  # a retry of a request we already handled: same answer, nothing re-applied
                prev = json.loads(row["response"])
                return S.FeedbackResponse(**{**prev, "duplicate": True, "diff": None})
        dec = self._safe_one(
            "SELECT shopper_id, policy, chosen_offer_id, created_at FROM decisions"
            " WHERE decision_id=?",
            (req.decision_id,),
        )
        if not dec:
            # the decision's log write may still be in the backlog (database was locked)
            with self.engine._mu:
                pend = self.engine.pending.get(req.decision_id)
            if pend is None:
                raise KeyError(req.decision_id)
            dec = {
                "shopper_id": pend.ctx.shopper_id,
                "policy": pend.policy,
                "chosen_offer_id": pend.offer.id,
                "created_at": pend.ctx.ts,
            }
        if self._safe_one("SELECT 1 FROM feedback WHERE decision_id=?", (req.decision_id,)):
            return S.FeedbackResponse(recorded=False, duplicate=True, learned=False)
        if not dec["chosen_offer_id"]:
            raise ValueError("no offer was shown for this decision")
        if time.time() - float(dec["created_at"]) > self.ATTRIBUTION_WINDOW_S:
            raise ValueError("attribution window expired for this decision")
        # bot-burst filter: a shopper sending feedback faster than a person can is served and
        # recorded, but excluded from learning so scripted traffic cannot steer the models
        burst = self._burst.take(str(dec["shopper_id"])) > 0
        if burst:
            self.bot_filtered += 1
        diff = self.engine.feedback(req.decision_id, req.outcome, ts=time.time(), learn=not burst)
        self.persist_after_feedback(
            dec["shopper_id"], dec["policy"], req.outcome, dec["chosen_offer_id"]
        )
        resp = S.FeedbackResponse(recorded=True, diff=diff, learned=diff is not None and not burst)
        if req.idempotency_key:
            self.db.write_or_defer(
                [
                    (
                        "INSERT OR IGNORE INTO idempotency(key, response, created_at) VALUES(?,?,?)",
                        (req.idempotency_key, resp.model_dump_json(exclude={"diff"}), time.time()),
                    )
                ]
            )
        return resp

    def persist_after_feedback(
        self, shopper_id: str, policy: str, outcome: str, offer_id: str
    ) -> None:
        st = self.engine.state.history(shopper_id, time.time(), "ticketing")
        self.sink.save_affinity(shopper_id, st.affinity)
        if outcome == "accept":
            o = self.engine.offers[offer_id]
            day = utc_day(time.time())
            adv = self.world.advertisers[o.advertiser]
            self.sink.book_spend(
                adv.id, day, adv.daily_budget, self.engine.ledger.spent(adv.id, day)
            )
        for name in {policy, "popularity"}:
            n = self._since_ckpt.get(name, 0) + 1
            if n >= CHECKPOINT_EVERY:
                try:
                    save_policy(self.db, self.engine.policies[name])
                    n = 0
                except sqlite3.Error:  # best effort: try again after the next feedback
                    self.checkpoint_failures += 1
            self._since_ckpt[name] = n

    def checkpoint_all(self) -> None:
        """Shutdown: replay any backlogged log writes, then save learned model state."""
        self.db.flush_pending()
        for p in self.engine.policies.values():
            if p.learns:
                try:
                    save_policy(self.db, p)
                except sqlite3.Error:
                    self.checkpoint_failures += 1

    # ------------------------------------------------------------ config
    def _apply_retailer_overrides(self) -> None:
        """Guardrails saved from the Partner Console win over config/retailers.yaml."""
        for row in self.db.query("SELECT retailer_id, spec FROM retailer_settings"):
            r = self.world.retailers.get(row["retailer_id"])
            if r is None:
                continue
            o = json.loads(row["spec"])
            self.world.retailers[r.id] = dataclasses.replace(
                r,
                max_offers_per_session=int(o["max_offers_per_session"]),
                max_abandon_rate=float(o["max_abandon_rate"]),
                placements_enabled=tuple(o["placements_enabled"]),
                excluded_categories=tuple(o["excluded_categories"]),
                excluded_advertisers=tuple(o["excluded_advertisers"]),
            )

    def reload_config(self, new: World) -> dict[str, Any]:
        """Apply a freshly loaded config to the running engine. Learned state is untouched."""
        w = self.world
        added: list[str] = []
        changed: list[str] = []
        for oid, o in new.offers.items():
            cur = self.engine.offers.get(oid)
            if cur is None:
                self.engine.add_offer(o)
                added.append(oid)
            elif dataclasses.replace(o, launched_at=cur.launched_at, campaign=cur.campaign) != cur:
                merged = dataclasses.replace(o, launched_at=cur.launched_at, campaign=cur.campaign)
                self.engine.offers[oid] = merged
                w.offers[oid] = merged
                changed.append(oid)
        r_changed = [rid for rid, r in new.retailers.items() if w.retailers.get(rid) != r]
        for rid in r_changed:
            w.retailers[rid] = new.retailers[rid]
        a_changed = [a for a, v in new.advertisers.items() if w.advertisers.get(a) != v]
        for a in a_changed:
            w.advertisers[a] = new.advertisers[a]
        flags_before = w.flags.as_dict()
        w.flags.offer_sequence = new.flags.offer_sequence
        w.flags.per_shopper_layer = new.flags.per_shopper_layer
        w.flags.explainer_detail = new.flags.explainer_detail
        w.relevance_floor = new.relevance_floor
        w.decision_timeout_ms = new.decision_timeout_ms
        self._apply_retailer_overrides()
        for oid in added + changed:
            self.db.exec(
                "INSERT OR REPLACE INTO offers(offer_id, spec, launched_at, active) VALUES(?,?,?,1)",
                (oid, offer_spec(self.engine.offers[oid]), self.engine.offers[oid].launched_at),
            )
        return {
            "offers_added": added,
            "offers_changed": changed,
            "retailers_changed": r_changed,
            "advertisers_changed": a_changed,
            "flags_changed": w.flags.as_dict() != flags_before,
        }

    # ------------------------------------------------------------ cold start
    def launch_offer(self, offer: Offer) -> None:
        self.engine.add_offer(offer)
        self.db.exec(
            "INSERT OR REPLACE INTO offers(offer_id, spec, launched_at, active) VALUES(?,?,?,1)",
            (offer.id, offer_spec(offer), offer.launched_at),
        )
