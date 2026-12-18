"""Crowd runner: replays contexts through the engine and samples outcomes from the hidden rule."""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

import numpy as np
import pandas as pd

from tme.config import World, data_dir, load_world
from tme.core.engine import Engine
from tme.core.features import FeatureSpace
from tme.core.sink import DecisionSink, MemorySink
from tme.policies.registry import build_policies
from tme_sim.hidden_rule import HiddenRule, Situation


def load_crowd(n: int | None = None, offset: int = 0) -> pd.DataFrame:
    df = pd.read_parquet(data_dir() / "processed" / "crowd_contexts.parquet")
    df = df.iloc[offset:] if n is None else df.iloc[offset : offset + n]
    return df.reset_index(drop=True)


def make_engine(
    world: World | None = None,
    seed: int = 0,
    sink: DecisionSink | None = None,
    policy_overrides: dict[str, dict[str, Any]] | None = None,
    per_shopper_layer: bool | None = None,
) -> Engine:
    world = world or load_world()
    if per_shopper_layer is not None:
        world.flags.per_shopper_layer = per_shopper_layer
    if policy_overrides:
        for name, params in policy_overrides.items():
            world.policies[name].params.update(params)
    fs = FeatureSpace(world)
    pols = build_policies(world, fs.dim, fs.schema_hash)
    return Engine(world, pols, features=fs, sink=sink or MemorySink(), seed=seed)


def day_of(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts, dt.UTC).strftime("%Y-%m-%d")


@dataclass
class StepResult:
    outcome: str
    reward: float
    oracle_ev: float
    chosen_true_ev: float
    p_true: float


class CrowdRunner:
    def __init__(self, engine: Engine, rule: HiddenRule, seed: int = 0) -> None:
        self.engine = engine
        self.rule = rule
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self._truth_sink: Callable[[dict[str, Any]], None] | None = None

    def set_truth_sink(self, fn: Callable[[dict[str, Any]], None]) -> None:
        self._truth_sink = fn

    def _situation(self, ctx: Any, offer: Any) -> Situation:
        h = ctx.history
        return Situation(
            shopper_id=ctx.shopper_id,
            vertical=ctx.vertical,
            local_hour=ctx.local_hour,
            weekday=ctx.weekday,
            device=ctx.device,
            segment=ctx.segment,
            persona=ctx.persona,
            basket_value=ctx.basket_value,
            exposures_7d=h.exposures_7d.get(offer.id, 0),
            already_converted=offer.id in h.converted,
            sibling_converted=bool(set(offer.tags) & h.accepted_tags)
            and offer.id not in h.converted,
            placement=ctx.placement,
        )

    consent_share: float = 0.0  # fraction of crowd shoppers on contextual consent

    def consent_for(self, shopper_id: str) -> str:
        h = int(hashlib.sha256(f"consent:{shopper_id}".encode()).hexdigest()[:8], 16) / 2**32
        return "contextual" if h < self.consent_share else "full"

    def context_for(
        self, row_: Any, placement: str = "confirmation", session_id: str | None = None
    ) -> Any:
        row: Any = row_
        ts = float(row.ts)
        persona = None if (row.persona is None or row.persona != row.persona) else str(row.persona)
        return self.engine.build_context(
            shopper_id=row.shopper_id,
            retailer_id=row.retailer_id,
            basket_value=float(row.basket_value),
            n_items=int(row.n_items),
            categories=tuple(json.loads(row.categories)),
            device=row.device,
            local_hour=int(row.local_hour),
            weekday=int(row.weekday),
            ts=ts,
            day=day_of(ts),
            segment=row.segment,
            persona=persona,
            placement=placement,
            session_id=session_id,
            consent=self.consent_for(str(row.shopper_id)),
        )

    def step(self, row_: Any, policy: str, with_diff: bool = False) -> tuple[StepResult, Any]:
        row: Any = row_
        eng = self.engine
        ts = float(row.ts)
        ctx = self.context_for(row)
        d = eng.decide(ctx, policy, source="crowd", rule_version=self.rule.version, explain=False)
        # truth, from the simulator's side only
        draws = np.random.default_rng([self.seed, int(row.ctx_id)])
        noise, ua, ud = float(draws.normal()), float(draws.random()), float(draws.random())
        elig = [eng.offers[c.offer_id] for c in d.candidates if c.eligible]
        p_by_offer = {o.id: self.rule.p_true(self._situation(ctx, o), o) for o in elig}
        oracle = max((p_by_offer[o.id] * o.payout for o in elig), default=0.0)
        if d.offer is None:
            res = StepResult("none", 0.0, oracle, 0.0, 0.0)
        else:
            s = dataclasses.replace(
                self._situation(ctx, d.offer), creative=d.creative, layout=d.layout
            )
            outcome = self.rule.outcome(s, d.offer, noise, ua, ud)
            ptrue = p_by_offer[d.offer.id]
            reward = d.offer.payout if outcome == "accept" else 0.0
            res = StepResult(outcome, reward, oracle, ptrue * d.offer.payout, ptrue)
            eng.feedback(d.decision_id, outcome, ts=ts, with_diff=with_diff)
        if self._truth_sink:
            self._truth_sink(
                {
                    "decision_id": d.decision_id,
                    "p_true": res.p_true,
                    "oracle_ev": res.oracle_ev,
                    "chosen_true_ev": res.chosen_true_ev,
                    "rule_version": self.rule.version,
                }
            )
        return res, d

    def run(
        self,
        contexts: pd.DataFrame,
        policy: str,
        progress: Callable[[int], None] | None = None,
    ) -> pd.DataFrame:
        recs: list[dict[str, Any]] = []
        for i, row in enumerate(contexts.itertuples()):
            res, d = self.step(row, policy)
            row = cast(Any, row)
            recs.append(
                {
                    "i": i,
                    "ctx_id": int(row.ctx_id),
                    "policy": policy,
                    "offer_id": d.offer.id if d.offer else None,
                    "advertiser": d.offer.advertiser if d.offer else None,
                    "outcome": res.outcome,
                    "reward": res.reward,
                    "retailer_share": d.offer.retailer_share if d.offer else 0.0,
                    "oracle_ev": res.oracle_ev,
                    "chosen_true_ev": res.chosen_true_ev,
                    "p_true": res.p_true,
                    "p_pred": d.p_accept,
                    "p_std": d.p_std,
                    "propensity": d.propensity,
                    "explore": d.explore,
                    "fallback": d.fallback_used,
                    "latency_ms": d.latency_ms,
                    "n_eligible": d.n_eligible,
                    "device": row.device,
                    "vertical": row.vertical,
                    "segment": row.segment,
                    "hour": int(row.local_hour),
                    "ts": float(row.ts),
                }
            )
            if progress and i % 1000 == 0:
                progress(i)
        df = pd.DataFrame(recs)
        df["regret"] = df["oracle_ev"] - df["chosen_true_ev"]
        return df
