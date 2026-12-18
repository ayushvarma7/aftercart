"""Experiment suites: learning curves, regret, cold start, drift, shopper-layer ablation."""

from __future__ import annotations

import dataclasses
from typing import Any

import numpy as np
import pandas as pd

from tme.config import load_world
from tme.measurement.metrics import bootstrap_ci, paired_lift_ci
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, make_engine


def rolling(x: np.ndarray[Any, Any], w: int) -> list[float]:
    return [float(x[max(0, i - w) : i].mean()) for i in range(w, len(x) + 1, w)]


def learning_curves(
    contexts: pd.DataFrame, policies: list[str], seed: int, window: int = 2000
) -> dict[str, Any]:
    out: dict[str, Any] = {"window": window, "series": {}}
    for pol in policies:
        eng = make_engine(load_world(), seed=seed)
        df = CrowdRunner(eng, HiddenRule("rule_v1"), seed=seed).run(contexts, pol)
        out["series"][pol] = {
            "x": list(range(window, len(df) + 1, window)),
            "rpt": rolling(df["reward"].to_numpy(), window),
            "regret": rolling(df["regret"].to_numpy(), window),
            "cum_regret": [
                float(v) for v in np.cumsum(df["regret"].to_numpy())[window - 1 :: window]
            ],
            "explore": rolling(df["explore"].to_numpy().astype(float), window),
            "rpt_total": bootstrap_ci(df["reward"].to_numpy(), seed=1),
            "final_regret_per_1k": float(df["regret"].to_numpy()[-window:].mean() * 1000),
        }
    return out


def layer_ablation(
    contexts: pd.DataFrame, policy: str, seed: int, taste_sds: tuple[float, ...] = (0.5, 0.9)
) -> dict[str, Any]:
    out: dict[str, Any] = {"policy": policy, "worlds": {}}
    for sd in taste_sds:
        rewards: dict[str, np.ndarray[Any, Any]] = {}
        for label, on in (("off", False), ("on", True)):
            eng = make_engine(load_world(), seed=seed, per_shopper_layer=on)
            df = CrowdRunner(eng, HiddenRule("rule_v1", taste_sd=sd), seed=seed).run(
                contexts, policy
            )
            rewards[label] = df["reward"].to_numpy()
        out["worlds"][f"taste_sd={sd}"] = {
            "rpt_off": float(rewards["off"].mean()),
            "rpt_on": float(rewards["on"].mean()),
            "lift_on_vs_off": paired_lift_ci(rewards["on"], rewards["off"], seed=5),
        }
    return out


def _oracle_rank(runner: CrowdRunner, d: Any, offer_id: str) -> int | None:
    eng = runner.engine
    elig = [eng.offers[c.offer_id] for c in d.candidates if c.eligible]
    if offer_id not in {o.id for o in elig}:
        return None
    ev = {o.id: runner.rule.p_true(runner._situation(d.ctx, o), o) * o.payout for o in elig}
    order = sorted(ev, key=lambda k: -ev[k])
    return order.index(offer_id) + 1


def cold_start(
    contexts: pd.DataFrame,
    policy: str,
    seed: int,
    warmup: int = 8000,
    lift: float = 1.2,
    template: str = "stream_30",
    payout: float = 18.0,
) -> dict[str, Any]:
    """Launch a genuinely good new offer after warm-up; track its rank vs the true rank."""
    world = load_world()
    eng = make_engine(world, seed=seed)
    runner = CrowdRunner(eng, HiddenRule("rule_v1"), seed=seed)
    new_id = "new_cold"
    ranks: list[tuple[int, int, int]] = []  # (opportunity#, policy rank, oracle rank)
    shown: list[int] = []
    opp = 0
    for i, row in enumerate(contexts.itertuples()):
        if i == warmup:
            tpl = eng.offers[template]
            eng.add_offer(dataclasses.replace(tpl, id=new_id, title="Cinema Pass", payout=payout))
            runner.rule.offer_lift[new_id] = lift
        _, d = runner.step(row, policy)
        if i >= warmup:
            cand = next((c for c in d.candidates if c.offer_id == new_id), None)
            if cand is not None and cand.eligible and cand.rank:
                opp += 1
                o_rank = _oracle_rank(runner, d, new_id)
                if o_rank is not None:
                    ranks.append((opp, cand.rank, o_rank))
                shown.append(int(d.offer is not None and d.offer.id == new_id))
    arr = np.array(ranks)
    w = 100
    steps = list(range(w, len(arr) + 1, w))
    pol_rank = [float(arr[s - w : s, 1].mean()) for s in steps]
    true_rank = [float(arr[s - w : s, 2].mean()) for s in steps]
    reached = next(
        (s for s, a, b in zip(steps, pol_rank, true_rank, strict=True) if a <= b + 0.5), None
    )
    return {
        "policy": policy,
        "warmup": warmup,
        "opportunities": steps,
        "policy_mean_rank": pol_rank,
        "oracle_mean_rank": true_rank,
        "impressions_to_correct_rank": reached,
        "first_100_rank": pol_rank[0] if pol_rank else None,
        "share_shown_first_500": float(np.mean(shown[:500])) if shown else 0.0,
        "n_opportunities": int(opp),
    }


def drift(
    contexts: pd.DataFrame, policies: list[str], seed: int, switch_at: int, window: int = 1000
) -> dict[str, Any]:
    """Run rule_v1 then rule_v2; efficiency = realised reward / oracle expected reward."""
    out: dict[str, Any] = {"switch_at": switch_at, "window": window, "series": {}}
    for pol in policies:
        eng = make_engine(load_world(), seed=seed)
        rule = HiddenRule("rule_v1")
        runner = CrowdRunner(eng, rule, seed=seed)
        recs: list[tuple[float, float]] = []
        for i, row in enumerate(contexts.itertuples()):
            if i == switch_at:
                rule.set_version("rule_v2")
            res, _ = runner.step(row, pol)
            recs.append((res.reward, res.oracle_ev))
        a = np.array(recs)
        xs = list(range(window, len(a) + 1, window))
        eff = [
            float(a[s - window : s, 0].sum() / max(a[s - window : s, 1].sum(), 1e-9)) for s in xs
        ]
        pre = [e for s, e in zip(xs, eff, strict=True) if s <= switch_at][-3:]
        base = float(np.mean(pre)) if pre else 0.0
        post = [(s, e) for s, e in zip(xs, eff, strict=True) if s > switch_at]
        dip = min((e for _, e in post), default=base)
        recovered = next(
            (s - switch_at for s, e in post if e >= 0.95 * base and s > switch_at + window), None
        )
        out["series"][pol] = {
            "x": xs,
            "efficiency": eff,
            "pre_drift_efficiency": base,
            "min_post_drift_efficiency": dip,
            "recovery_decisions": recovered,
        }
    return out
