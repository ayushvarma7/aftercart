"""OPE validation in the simulator plus an A/B harness demo.

python scripts/run_ope.py --n 40000 --offset 100000 --seed 51 --out ../reports/ope.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tme.config import load_world  # noqa: E402
from tme.measurement.ope import ab_test, required_n_per_arm  # noqa: E402
from tme_sim.hidden_rule import HiddenRule  # noqa: E402
from tme_sim.ope_synth import run_validation  # noqa: E402
from tme_sim.runner import CrowdRunner, load_crowd, make_engine  # noqa: E402


def ab_demo(contexts, a: str, b: str, seed: int) -> dict:
    """Split contexts 50/50 at random; run policy A on one half and B on the other."""
    rng = np.random.default_rng(seed)
    flag = rng.random(len(contexts)) < 0.5
    rew = {}
    for name, mask in ((a, ~flag), (b, flag)):
        eng = make_engine(load_world(), seed=seed)
        df = CrowdRunner(eng, HiddenRule("rule_v1"), seed=seed).run(
            contexts[mask].reset_index(drop=True), name
        )
        rew[name] = df["reward"].to_numpy()
    res = ab_test(rew[a], rew[b])
    sd = float(np.concatenate([rew[a], rew[b]]).std(ddof=1))
    return {
        "a": a,
        "b": b,
        **res.to_dict(),
        "reward_sd": sd,
        "n_per_arm_for_10pct_lift": required_n_per_arm(sd, 0.10 * res.mean_a),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40000)
    ap.add_argument("--offset", type=int, default=60000)
    ap.add_argument("--seed", type=int, default=51)
    ap.add_argument("--targets", default="logistic,popularity")
    ap.add_argument("--out", default="../reports/ope.json")
    a = ap.parse_args()
    ctx = load_crowd(a.n, a.offset)
    targets = a.targets.split(",")
    syn = run_validation(ctx, targets, a.seed)
    ab = ab_demo(ctx, "popularity", "logistic", a.seed)
    out_path = Path(a.out)
    prev = json.loads(out_path.read_text()) if out_path.exists() else {}
    prev.update({"args": vars(a), "synthetic": syn, "ab": ab})
    out_path.write_text(json.dumps(prev, indent=2))
    for t in targets:
        print(
            t,
            "truth",
            round(syn["truth"][t], 3),
            {k: round(v["mean"], 3) for k, v in syn["estimates"][t].items()},
            "ess",
            round(syn["ess"][t]),
        )
    print("ab", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in ab.items()})


if __name__ == "__main__":
    main()
