"""Replay identical crowd traffic through each policy and compare (common random numbers).

    python scripts/run_comparison.py --policies random popularity logistic lin_ts \
        --n 20000 --offset 60000 --seed 31 --out reports/results.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


from tme.config import load_world, repo_root
from tme.measurement.metrics import bootstrap_ci, paired_lift_ci, summarize
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, load_crowd, make_engine


def run_one(
    policy: str,
    contexts: Any,
    seed: int,
    rule: str = "rule_v1",
    layer: bool | None = None,
    overrides: dict[str, dict[str, Any]] | None = None,
) -> Any:
    world = load_world()
    eng = make_engine(world, seed=seed, per_shopper_layer=layer, policy_overrides=overrides)
    runner = CrowdRunner(eng, HiddenRule(rule), seed=seed)
    return runner.run(contexts, policy)


def fmt_ci(t: Any, pct: bool = False) -> str:
    m, lo, hi = t
    return f"{m:.1%} ({lo:.1%} to {hi:.1%})" if pct else f"{m:.3f} ({lo:.3f} to {hi:.3f})"


def render_md(out: dict[str, Any]) -> str:
    a = out["args"]
    lines = [
        "# Policy comparison (identical replayed traffic)",
        "",
        f"Command: `python backend/scripts/run_comparison.py --policies {a['policies']} "
        f"--n {a['n']} --offset {a['offset']} --seed {a['seed']} --rule {a['rule']}`",
        "",
        "Same crowd contexts and common random numbers for every policy; each policy starts from "
        "a fresh engine. RPT = revenue per transaction (mean payout earned per checkout, including "
        "show-nothing as 0). CIs are 95% percentile bootstrap (400 resamples); lift is a paired bootstrap "
        "against random.",
        "",
        "| Policy | Accept rate (95% CI) | RPT (95% CI) | Lift vs random (95% CI) | Show-nothing | Explore | Mean regret | p95 ms |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for pol, r in out["results"].items():
        lift = r.get("lift_vs_random")
        lift_s = (
            "baseline"
            if pol == "random"
            else (f"{lift[0]:+.1%} ({lift[1]:+.1%} to {lift[2]:+.1%})" if lift else "n/a")
        )
        lines.append(
            f"| {pol} | {fmt_ci(r['accept_ci'], True)} | {fmt_ci(r['rpt_ci'])} | {lift_s} | "
            f"{r['show_nothing_rate']:.1%} | {r['explore_share']:.1%} | {r['mean_regret']:.3f} | {r['p95_ms']:.2f} |"
        )
    lines += [
        "",
        "Mean regret is oracle expected revenue minus chosen expected revenue per checkout, "
        "computed with the hidden rule (simulation only).",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--policies", nargs="+", default=["random", "popularity", "logistic"])
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--offset", type=int, default=60000)
    ap.add_argument("--seed", type=int, default=31)
    ap.add_argument("--rule", default="rule_v1")
    ap.add_argument("--out", type=Path, default=repo_root() / "reports" / "results.json")
    a = ap.parse_args()
    contexts = load_crowd(a.n, a.offset)
    rows: dict[str, Any] = {}
    series: dict[str, Any] = {}
    for pol in a.policies:
        df = run_one(pol, contexts, a.seed, a.rule)
        s = summarize(df)
        s["rpt_ci"] = bootstrap_ci(df["reward"].to_numpy(), seed=1)
        s["accept_ci"] = bootstrap_ci((df["outcome"] == "accept").to_numpy().astype(float), seed=2)
        s["mean_regret"] = float(df["regret"].mean())
        rows[pol] = s
        series[pol] = df["reward"].to_numpy()
        print(
            pol,
            {
                k: (round(v, 4) if isinstance(v, float) else v)
                for k, v in s.items()
                if k in ("rpt", "accept_rate", "p95_ms")
            },
            flush=True,
        )
    base = "random"
    if base in series:
        for pol in rows:
            rows[pol]["lift_vs_random"] = paired_lift_ci(series[pol], series[base], seed=3)
    out = {
        "command": " ".join(
            ["run_comparison.py", *[f"--{k} {v}" for k, v in vars(a).items() if k not in ("out",)]]
        ),
        "args": {k: (" ".join(v) if isinstance(v, list) else str(v)) for k, v in vars(a).items()},
        "results": rows,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1))
    a.out.with_suffix(".md").write_text(render_md(out))


if __name__ == "__main__":
    main()
