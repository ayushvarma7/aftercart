"""Validate OPE estimators in the simulator, where the target policy's true value is knowable.

Logging policy: uniform random over eligible offers (propensity 1/n_eligible, always logged).
Target policies: deterministic, so pi_e(a|x) is an indicator of the action the target would pick
in that context. Each target is asked what it would show with `commit=False`, on the same engine
state the logging decision saw, so targets and logs share one state trajectory.

Estimand: mean over the logged contexts of the target's true expected revenue p_true * payout,
from the hidden rule (zero when the target shows nothing). Reward model for DR: the target
model's own P(accept) * payout, deliberately imperfect.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from tme.config import load_world
from tme.measurement.ope import effective_sample_size, estimate_all
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, make_engine


def collect(contexts: pd.DataFrame, targets: list[str], seed: int) -> dict[str, Any]:
    eng = make_engine(load_world(), seed=seed)
    runner = CrowdRunner(eng, HiddenRule("rule_v1"), seed=seed)
    n = len(contexts)
    log_a: list[str | None] = []
    log_r = np.zeros(n)
    log_pb = np.zeros(n)
    tgt: dict[str, dict[str, list[Any]]] = {t: {"a": [], "q": [], "truth": []} for t in targets}
    for i, row in enumerate(contexts.itertuples()):
        ctx = runner.context_for(row)
        for t in targets:
            d = eng.decide(ctx, t, source="ope", explain=False, commit=False)
            tgt[t]["a"].append(d.offer.id if d.offer else None)
            tgt[t]["q"].append(
                {
                    c.offer_id: c.p * eng.offers[c.offer_id].payout
                    for c in d.candidates
                    if c.eligible
                }
            )
            ev = 0.0
            if d.offer is not None:
                ev = runner.rule.p_true(runner._situation(ctx, d.offer), d.offer) * d.offer.payout
            tgt[t]["truth"].append(ev)
        res, d = runner.step(row, "random")
        log_a.append(d.offer.id if d.offer else None)
        log_r[i] = res.reward
        log_pb[i] = d.propensity
    return {"a": np.array(log_a, dtype=object), "r": log_r, "pb": log_pb, "targets": tgt}


def run_validation(
    contexts: pd.DataFrame, targets: list[str], seed: int, n_boot: int = 300
) -> dict[str, Any]:
    c = collect(contexts, targets, seed)
    r, a_log, pb = c["r"], c["a"], c["pb"]
    out: dict[str, Any] = {"truth": {}, "estimates": {}, "ess": {}, "behavior_rpt": float(r.mean())}
    for t in targets:
        info = c["targets"][t]
        a_e = np.array(info["a"], dtype=object)
        # a target that shows nothing earns exactly 0, so only matching, non-empty actions count
        match = np.array([x is not None and x == y for x, y in zip(a_e, a_log, strict=True)])
        w = match.astype(float) / pb
        q_log = np.array([q.get(a, 0.0) for q, a in zip(info["q"], a_log, strict=True)])
        q_tgt = np.array([q.get(o, 0.0) if o else 0.0 for q, o in zip(info["q"], a_e, strict=True)])
        out["estimates"][t] = estimate_all(r, w, q_log, q_tgt, n_boot=n_boot, seed=seed)
        out["truth"][t] = float(np.mean(info["truth"]))
        out["ess"][t] = effective_sample_size(w)
    return out
