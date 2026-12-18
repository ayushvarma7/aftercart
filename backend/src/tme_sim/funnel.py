"""Funnel simulator: one shopper session walks cart -> payment -> confirmation -> order status.

Each placement is a separate decision made by the same engine, in the same checkout session
(so later placements see what was shown earlier). Outcomes come from the hidden rule, with
common random numbers per (context, step) so two configurations are compared on identical
shoppers. Abandonment (leaving the checkout because of a poorly fitting cart or payment offer)
costs the retailer the order margin, which is what the guardrail protects.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
import pandas as pd

from tme.core.guardrail import ORDER_MARGIN
from tme_sim.runner import CrowdRunner

STEPS = ("cart", "payment", "confirmation", "order_status")


@dataclass(frozen=True)
class FunnelConfig:
    placements: tuple[str, ...] = STEPS
    confirmation_slots: int = 1  # offers shown in sequence on the confirmation page
    guardrail: bool = True
    policy: str = "lin_ts"


@dataclass
class FunnelResult:
    sessions: pd.DataFrame
    placements: pd.DataFrame = field(default_factory=pd.DataFrame)


class FunnelRunner:
    def __init__(self, runner: CrowdRunner, cfg: FunnelConfig) -> None:
        self.r = runner
        self.cfg = cfg
        runner.engine.guardrail.enabled = cfg.guardrail
        wr = runner.engine.world.retailers
        for rid, ret in list(wr.items()):
            wr[rid] = replace(ret, placements_enabled=tuple(cfg.placements))

    def _draws(self, ctx_id: int, step: int) -> tuple[float, float, float, float]:
        g = np.random.default_rng([self.r.seed, ctx_id, step + 1])
        return float(g.normal()), float(g.random()), float(g.random()), float(g.random())

    def _one(self, row: Any, step: int, placement: str, sid: str) -> dict[str, Any] | None:
        r = self.r
        eng = r.engine
        ctx = r.context_for(row, placement=placement, session_id=sid)
        d = eng.decide(
            ctx, self.cfg.policy, source="crowd", rule_version=r.rule.version, explain=False
        )
        if d.offer is None:
            return None
        noise, ua, ud, uab = self._draws(int(row.ctx_id), step)
        s = dataclasses.replace(r._situation(ctx, d.offer), creative=d.creative, layout=d.layout)
        ptrue = r.rule.p_true(s, d.offer)
        outcome = r.rule.outcome(s, d.offer, noise, ua, ud)
        abandon = uab < r.rule.abandon_prob(s, ptrue)
        if abandon:
            outcome = "abandon"
        eng.feedback(d.decision_id, outcome, ts=float(row.ts), with_diff=False)
        return {
            "placement": placement,
            "offer_id": d.offer.id,
            "outcome": outcome,
            "reward": d.offer.payout if outcome == "accept" else 0.0,
            "p_true": ptrue,
            "p_pred": d.p_accept,
        }

    def session(self, row: Any) -> list[dict[str, Any]]:
        sid = f"s{int(row.ctx_id)}"
        out: list[dict[str, Any]] = []
        step = 0
        for pl in self.cfg.placements:
            slots = self.cfg.confirmation_slots if pl == "confirmation" else 1
            for _ in range(slots):
                rec = self._one(row, step, pl, sid)
                step += 1
                if rec is None:
                    break
                out.append(rec)
                if rec["outcome"] == "abandon":
                    return out
                if rec["outcome"] == "dismiss":
                    break
        return out

    def run(self, contexts: pd.DataFrame) -> FunnelResult:
        rows: list[dict[str, Any]] = []
        recs: list[dict[str, Any]] = []
        for row_ in contexts.itertuples():
            row: Any = row_
            ev = self.session(row)
            revenue = sum(e["reward"] for e in ev)
            abandoned = any(e["outcome"] == "abandon" for e in ev)
            lost = ORDER_MARGIN * float(row.basket_value) if abandoned else 0.0
            rows.append(
                {
                    "ctx_id": int(row.ctx_id),
                    "revenue": revenue,
                    "abandoned": abandoned,
                    "lost_margin": lost,
                    "net": revenue - lost,
                    "n_shown": len(ev),
                    "n_accepts": sum(e["outcome"] == "accept" for e in ev),
                }
            )
            for e in ev:
                recs.append({"ctx_id": int(row.ctx_id), **e})
        return FunnelResult(pd.DataFrame(rows), pd.DataFrame(recs))


def summarize(res: FunnelResult) -> dict[str, float]:
    s = res.sessions
    out: dict[str, float] = {
        "revenue_per_session": float(s["revenue"].mean()),
        "net_per_session": float(s["net"].mean()),
        "abandon_rate": float(s["abandoned"].mean()),
        "offers_per_session": float(s["n_shown"].mean()),
    }
    p = res.placements
    for pl in STEPS:
        sub = p[p["placement"] == pl] if len(p) else p
        out[f"accept_{pl}"] = float((sub["outcome"] == "accept").mean()) if len(sub) else 0.0
        out[f"shown_{pl}"] = float(len(sub) / max(len(s), 1))
    return out
