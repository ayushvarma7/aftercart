"""Phase 4 measurements, 5 seeds each: GBM vs LR vs TS, network learning, consent, creatives.

    python backend/scripts/run_phase4.py --n 10000 --seeds 31 32 33 34 35

Every configuration replays the same held-out crowd block (offset 60000) with common random
numbers; the seed changes the engine and the simulator's noise. Numbers are mean and 95%
t-interval across seeds; "paired" is the per-seed difference to the baseline row.
"""

from __future__ import annotations

import argparse
import json
from typing import Any

import numpy as np
from scipy import stats

from tme.config import load_world, repo_root
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, load_crowd, make_engine


def ci(xs: list[float]) -> tuple[float, float]:
    a = np.asarray(xs)
    half = float(stats.t.ppf(0.975, len(a) - 1) * a.std(ddof=1) / np.sqrt(len(a)))
    return float(a.mean()), half


def run(
    policy: str, seed: int, n: int, offset: int, flags: dict[str, bool], consent: float
) -> dict[str, Any]:
    world = load_world()
    for k, v in flags.items():
        setattr(world.flags, k, v)
    eng = make_engine(world, seed=seed)
    runner = CrowdRunner(eng, HiddenRule("rule_v1"), seed=seed)
    runner.consent_share = consent
    df = runner.run(load_crowd(n, offset), policy)
    out: dict[str, Any] = {
        "rpt": float(df["reward"].mean()),
        "accept": float((df["outcome"] == "accept").mean()),
        "p95_ms": float(df["latency_ms"].quantile(0.95)),
    }
    out["arms"] = eng.creatives.summary()["mobile"]
    return out


GROUPS: dict[str, dict[str, dict[str, Any]]] = {
    "Models (revenue per checkout)": {
        "popularity": {"policy": "popularity"},
        "logistic regression": {"policy": "logistic"},
        "gradient boosting": {"policy": "gbm"},
        "Thompson sampling (lin_ts)": {"policy": "lin_ts"},
    },
    "Network learning (cold-start Thompson sampling)": {
        "network on (shared model)": {"policy": "lin_ts_cold"},
        "network off (one model per retailer)": {
            "policy": "lin_ts_cold",
            "flags": {"network_learning": False},
        },
    },
    "Consent (lin_ts)": {
        "everyone consents": {"policy": "lin_ts"},
        "half contextual": {"policy": "lin_ts", "consent": 0.5},
        "all contextual": {"policy": "lin_ts", "consent": 1.0},
    },
    "Creative and layout optimization (lin_ts)": {
        "fixed plain card": {"policy": "lin_ts", "flags": {"creative_optimization": False}},
        "optimized": {"policy": "lin_ts"},
    },
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10000)
    ap.add_argument("--offset", type=int, default=60000)
    ap.add_argument("--seeds", type=int, nargs="+", default=[31, 32, 33, 34, 35])
    a = ap.parse_args()
    res: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for g, cfgs in GROUPS.items():
        res[g] = {}
        for name, c in cfgs.items():
            res[g][name] = []
            for seed in a.seeds:
                r = run(c["policy"], seed, a.n, a.offset, c.get("flags", {}), c.get("consent", 0.0))
                res[g][name].append(r)
                print(g, name, seed, round(r["rpt"], 3), round(r["accept"], 4), flush=True)
    lines = [
        "# Phase 4 measurements",
        "",
        f"Command: `python backend/scripts/run_phase4.py --n {a.n} --seeds "
        f"{' '.join(map(str, a.seeds))}`",
        "",
        f"{a.n} held-out crowd checkouts per run (confirmation placement), {len(a.seeds)} seeds. "
        "Mean ± 95% t-interval across seeds. Paired = per-seed difference to the first row.",
        "",
    ]
    for g, cfgs in res.items():
        names = list(cfgs)
        base = [r["rpt"] for r in cfgs[names[0]]]
        lines += [
            f"## {g}",
            "",
            "| Configuration | RPT | Accept rate | Paired RPT diff |",
            "|---|---|---|---|",
        ]
        for name in names:
            rpt = [r["rpt"] for r in cfgs[name]]
            acc = [r["accept"] for r in cfgs[name]]
            m, h = ci(rpt)
            am, ah = ci(acc)
            diff = (
                "baseline"
                if name == names[0]
                else "{:+.3f} ± {:.3f}".format(*ci([x - b for x, b in zip(rpt, base, strict=True)]))
            )
            lines.append(f"| {name} | {m:.3f} ± {h:.3f} | {am:.4f} ± {ah:.4f} | {diff} |")
        lines.append("")
    # which treatment did the optimizer converge on for mobile shoppers?
    arms = [r["arms"] for r in res["Creative and layout optimization (lin_ts)"]["optimized"]]
    tot: dict[tuple[str, str], int] = {}
    for run_arms in arms:
        for x in run_arms:
            k = (str(x["creative"]), str(x["layout"]))
            tot[k] = tot.get(k, 0) + int(x["shown"])
    top = sorted(tot.items(), key=lambda kv: -kv[1])[:3]
    lines += [
        "Most shown treatments for mobile shoppers (all seeds): "
        + ", ".join(f"{c}+{lay} ({n})" for (c, lay), n in top),
        "",
    ]
    d = repo_root() / "reports"
    (d / "phase4.json").write_text(json.dumps(res, indent=1, default=float))
    (d / "phase4.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
