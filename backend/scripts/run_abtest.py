"""Sequential A/B experiments on the simulator, 5 seeds each, written to reports/abtest.json.

python backend/scripts/run_abtest.py --n-max 12000 --seeds 31 32 33 34 35
"""

from __future__ import annotations

import argparse
import json

from tme.config import repo_root
from tme_sim.abtest import Arm, run_ab

SCENARIOS = {
    "Thompson sampling vs popularity": (Arm("popularity"), Arm("lin_ts")),
    "Random offers vs Thompson sampling (harm)": (Arm("lin_ts"), Arm("random")),
    "A/A: Thompson sampling vs itself": (Arm("lin_ts"), Arm("lin_ts")),
    "Creative optimization on vs off": (
        Arm("lin_ts", (("creative_optimization", False),)),
        Arm("lin_ts"),
    ),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-max", type=int, default=12000)
    ap.add_argument("--seeds", type=int, nargs="+", default=[31, 32, 33, 34, 35])
    a = ap.parse_args()
    out: dict[str, object] = {"n_max": a.n_max, "seeds": a.seeds, "scenarios": {}}
    for name, (c, t) in SCENARIOS.items():
        runs = []
        for seed in a.seeds:
            r = run_ab(c, t, n_max=a.n_max, seed=seed)
            print(name, seed, r.verdict, r.stopped_at, flush=True)
            runs.append(
                {
                    "seed": seed,
                    "verdict": r.verdict,
                    "reason": r.reason,
                    "stopped_at": r.stopped_at,
                    "looks": r.looks,
                    "guardrails": r.guardrails,
                }
            )
        out["scenarios"][name] = runs  # type: ignore[index]
    (repo_root() / "reports" / "abtest.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
