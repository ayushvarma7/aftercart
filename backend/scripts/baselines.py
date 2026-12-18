"""Milestone-1 baselines: random vs popularity vs oracle on the crowd, under the hidden rule.

    python scripts/baselines.py --n 20000 --seed 11

Minimal eligibility only (vertical + retailer exclusions); the full engine comes later.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from tme.config import data_dir, load_world
from tme_sim.hidden_rule import HiddenRule, Situation


def ci(x: np.ndarray, rng: np.random.Generator, B: int = 500) -> tuple[float, float, float]:
    idx = rng.integers(0, len(x), size=(B, len(x)))
    m = x[idx].mean(axis=1)
    return float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    world = load_world()
    crowd = pd.read_parquet(data_dir() / "processed" / "crowd_contexts.parquet").head(a.n)
    rule = HiddenRule("rule_v1")
    rng = np.random.default_rng(a.seed)
    offers = world.offer_list
    results: dict[str, list[float]] = {"random": [], "popularity": [], "oracle": []}
    acc: dict[str, list[int]] = {k: [] for k in results}
    stats = {o.id: [1.0, 20.0] for o in offers}  # accepts, shows (prior)
    for row in crowd.itertuples():
        r = world.retailers[row.retailer_id]
        el = [
            o
            for o in offers
            if row.vertical in o.verticals
            and o.competitor_category not in r.excluded_categories
            and o.advertiser not in r.excluded_advertisers
        ]
        s = Situation(
            row.shopper_id,
            row.vertical,
            int(row.local_hour),
            int(row.weekday),
            row.device,
            row.segment,
            row.persona,
            float(row.basket_value),
        )
        ptrue = [rule.p_true(s, o) for o in el]
        picks = {
            "random": int(rng.integers(len(el))),
            "popularity": int(np.argmax([stats[o.id][0] / stats[o.id][1] * o.payout for o in el])),
            "oracle": int(np.argmax([p * o.payout for p, o in zip(ptrue, el, strict=True)])),
        }
        for k, i in picks.items():
            out = rule.sample(s, el[i], rng)
            hit = out == "accept"
            acc[k].append(int(hit))
            results[k].append(el[i].payout if hit else 0.0)
            if k == "popularity":
                stats[el[i].id][1] += 1
                stats[el[i].id][0] += int(hit)
    cirng = np.random.default_rng(0)
    table = {}
    for k in results:
        rpt = ci(np.array(results[k]), cirng)
        ar = ci(np.array(acc[k], dtype=float), cirng)
        table[k] = {"rpt": rpt, "accept_rate": ar}
    print(
        json.dumps(
            {"n": len(crowd), "seed": a.seed, "rule": rule.version, "results": table}, indent=1
        )
    )


if __name__ == "__main__":
    main()
