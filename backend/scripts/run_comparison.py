"""Replay identical crowd traffic through each policy and compare (common random numbers).

    python scripts/run_comparison.py --policies random popularity logistic lin_ts \
        --n 20000 --offset 60000 --seed 31 --out reports/results.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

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
        "args": {k: str(v) for k, v in vars(a).items()},
        "results": rows,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1))
    np.save(a.out.with_suffix(".npy"), np.zeros(1))
    a.out.with_suffix(".npy").unlink()


if __name__ == "__main__":
    main()
