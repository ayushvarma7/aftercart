"""Sequential A/B test on the crowd simulator: two engines, same shoppers, paired outcomes.

Control and treatment each run their own engine (so each learns from its own traffic) over the
same checkout contexts, with common random numbers for the hidden truth. The per-context
reward difference feeds an always-valid mSPRT; guardrails are checked at every look.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from tme.config import load_world
from tme.measurement.sequential import MSPRT
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, load_crowd, make_engine

ALPHA = 0.05
GUARDRAILS = {
    "dismiss_rate": ("Dismiss rate", 0.02),  # treatment may not exceed control by more than 2 pp
    "show_nothing_rate": ("Shows nothing", 0.10),  # ... by more than 10 pp
    "p95_ms": ("p95 latency (ms)", 40.0),  # absolute ceiling for the treatment
}


@dataclass(frozen=True)
class Arm:
    policy: str
    flags: tuple[tuple[str, bool], ...] = ()
    consent: float = 0.0


@dataclass
class AbResult:
    verdict: str
    reason: str
    stopped_at: int
    looks: list[dict[str, Any]] = field(default_factory=list)
    guardrails: list[dict[str, Any]] = field(default_factory=list)


def _runner(arm: Arm, seed: int, truth_seed: int) -> CrowdRunner:
    world = load_world()
    for k, v in arm.flags:
        setattr(world.flags, k, v)
    eng = make_engine(world, seed=seed)
    r = CrowdRunner(eng, HiddenRule("rule_v1"), seed=truth_seed)
    r.consent_share = arm.consent
    return r


def guardrail_table(c: dict[str, float], t: dict[str, float]) -> list[dict[str, Any]]:
    rows = []
    for key, (label, limit) in GUARDRAILS.items():
        if key == "p95_ms":
            value, ok = t[key], t[key] <= limit
            rows.append(
                {
                    "key": key,
                    "label": label,
                    "control": c[key],
                    "treatment": value,
                    "limit": f"<= {limit:g}",
                    "ok": ok,
                }
            )
        else:
            diff = t[key] - c[key]
            rows.append(
                {
                    "key": key,
                    "label": label,
                    "control": c[key],
                    "treatment": t[key],
                    "limit": f"+{limit:.0%} max",
                    "ok": diff <= limit,
                }
            )
    return rows


def decide(p: float, lo: float, hi: float, guard_ok: bool, n: int, n_max: int) -> tuple[str, str]:
    if not guard_ok:
        return "do_not_ship", "A guardrail is breached."
    if p < ALPHA and lo > 0:
        return "ship", "Revenue uplift is statistically credible and guardrails hold."
    if p < ALPHA and hi < 0:
        return "do_not_ship", "The treatment lowers revenue."
    if n >= n_max:
        return "no_effect", "No detectable difference at the maximum sample size."
    return "keep_running", "Not enough evidence yet."


def run_ab(
    control: Arm,
    treatment: Arm,
    n_max: int = 12000,
    seed: int = 31,
    offset: int = 60000,
    look_every: int = 250,
    stop_early: bool = True,
) -> AbResult:
    rc = _runner(control, seed * 2, seed)
    rt = _runner(treatment, seed * 2 + 1, seed)
    contexts = load_crowd(n_max, offset)
    test = MSPRT(alpha=ALPHA)
    cols = ["reward", "dismiss", "none", "lat"]
    sums = {"c": dict.fromkeys(cols, 0.0), "t": dict.fromkeys(cols, 0.0)}
    lat: dict[str, list[float]] = {"c": [], "t": []}
    looks: list[dict[str, Any]] = []
    verdict, reason, guard = "keep_running", "", []
    n = 0
    for row in contexts.itertuples():
        n += 1
        out = {}
        for tag, r, arm in (("c", rc, control), ("t", rt, treatment)):
            res, d = r.step(row, arm.policy)
            s = sums[tag]
            s["reward"] += res.reward
            s["dismiss"] += res.outcome == "dismiss"
            s["none"] += res.outcome == "none"
            lat[tag].append(d.latency_ms)
            out[tag] = res.reward
        test.update(out["t"] - out["c"])
        if n % look_every == 0 or n == n_max:
            st = test.state()
            c = {
                "dismiss_rate": sums["c"]["dismiss"] / n,
                "show_nothing_rate": sums["c"]["none"] / n,
                "p95_ms": float(np.percentile(lat["c"], 95)),
            }
            t = {
                "dismiss_rate": sums["t"]["dismiss"] / n,
                "show_nothing_rate": sums["t"]["none"] / n,
                "p95_ms": float(np.percentile(lat["t"], 95)),
            }
            guard = guardrail_table(c, t)
            ok = all(g["ok"] for g in guard)
            verdict, reason = decide(st.p, st.lo, st.hi, ok, n, n_max)
            looks.append(
                {
                    "n": n,
                    "control_rpt": sums["c"]["reward"] / n,
                    "treatment_rpt": sums["t"]["reward"] / n,
                    "uplift": st.mean,
                    "lo": None if not np.isfinite(st.lo) else st.lo,
                    "hi": None if not np.isfinite(st.hi) else st.hi,
                    "p": st.p,
                    "verdict": verdict,
                }
            )
            if stop_early and verdict in ("ship", "do_not_ship"):
                break
    return AbResult(verdict, reason, n, looks, guard)
