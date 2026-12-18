"""Learning curves, regret, shopper-layer ablation, cold start and drift recovery.

python scripts/run_experiments.py --seed 41 --n 40000 --offset 60000 --out reports/experiments.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tme.config import repo_root
from tme_sim.experiments import cold_start, drift, layer_ablation, learning_curves
from tme_sim.runner import load_crowd


def md(out: dict[str, Any]) -> str:
    a = out["args"]
    L = [
        "# Learning, cold start, drift and shopper-layer experiments",
        "",
        f"Command: `python backend/scripts/run_experiments.py --seed {a['seed']} --n {a['n']} --offset {a['offset']}`",
        "",
        "## Learning curves and regret",
        "",
        "Rolling revenue per transaction (RPT) per 2,000 checkouts, and mean regret per 1,000 checkouts over the final window.",
        "",
        "| Policy | RPT (95% CI) | Regret / 1k, final window | RPT at 2k | RPT at 10k | RPT at 40k |",
        "|---|---|---|---|---|---|",
    ]
    for pol, s in out["learning"]["series"].items():
        r = s["rpt"]

        def at(k: int, r: list[float] = r) -> str:
            return f"{r[k]:.3f}" if len(r) > k else "n/a"

        m_, lo, hi = s["rpt_total"]
        L.append(
            f"| {pol} | {m_:.3f} ({lo:.3f} to {hi:.3f}) | {s['final_regret_per_1k']:.0f} | {at(0)} | {at(4)} | {at(len(r) - 1)} |"
        )
    L += [
        "",
        "## Per-shopper layer ablation",
        "",
        "Paired relative lift of RPT with the affinity/fatigue layer on vs off, same traffic and random draws.",
        "",
        "| World | RPT off | RPT on | Lift (95% CI) |",
        "|---|---|---|---|",
    ]
    for w, v in out["layer"]["worlds"].items():
        t = v["lift_on_vs_off"]
        L.append(
            f"| {w} | {v['rpt_off']:.3f} | {v['rpt_on']:.3f} | {t[0]:+.1%} ({t[1]:+.1%} to {t[2]:+.1%}) |"
        )
    L += [
        "",
        "## Cold start",
        "",
        f"A new offer (true appeal +1.2 logit, $18 payout) is launched after {out['cold'][0]['warmup']} warm-up checkouts. "
        "'Opportunities' are checkouts where it was eligible. Correct rank = policy mean rank within 0.5 of the true rank (windows of 100).",
        "",
        "| Policy | Mean rank, first 100 opps | Opportunities to correct rank | Share shown, first 500 opps |",
        "|---|---|---|---|",
    ]
    for c in out["cold"]:
        L.append(
            f"| {c['policy']} | {c['first_100_rank']:.2f} | {c['impressions_to_correct_rank'] or 'not reached'} | {c['share_shown_first_500']:.1%} |"
        )
    L += [
        "",
        "## Drift (rule_v1 to rule_v2)",
        "",
        f"Efficiency = realised revenue / oracle expected revenue per 1,000-checkout window. Switch after {out['drift']['switch_at']} checkouts. "
        "Recovery = checkouts after the switch until efficiency is back within 95% of its pre-drift level.",
        "",
        "| Policy | Pre-drift efficiency | Worst post-drift window | Recovery (checkouts) |",
        "|---|---|---|---|",
    ]
    for pol, s in out["drift"]["series"].items():
        L.append(
            f"| {pol} | {s['pre_drift_efficiency']:.1%} | {s['min_post_drift_efficiency']:.1%} | {s['recovery_decisions'] or 'not within horizon'} |"
        )
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=41)
    ap.add_argument("--n", type=int, default=40000)
    ap.add_argument("--offset", type=int, default=60000)
    ap.add_argument("--out", type=Path, default=repo_root() / "reports" / "experiments.json")
    a = ap.parse_args()
    ctx = load_crowd(a.n, a.offset)
    pols = [
        "random",
        "popularity",
        "logistic",
        "eps_greedy",
        "lin_ts_cold",
        "lin_ts",
        "lin_ts_discounted",
    ]
    print("learning curves", flush=True)
    learning = learning_curves(ctx, pols, a.seed)
    print("layer ablation", flush=True)
    layer = layer_ablation(ctx.head(20000), "logistic", a.seed)
    print("cold start", flush=True)
    cold = [cold_start(ctx, p, a.seed) for p in ("eps_greedy", "lin_ts_cold", "lin_ts")]
    print("drift", flush=True)
    dr = drift(
        ctx,
        ["logistic", "popularity", "eps_greedy", "lin_ts", "lin_ts_discounted"],
        a.seed,
        switch_at=a.n // 2,
    )
    out = {
        "args": {k: str(v) for k, v in vars(a).items()},
        "learning": learning,
        "layer": layer,
        "cold": cold,
        "drift": dr,
    }
    a.out.write_text(json.dumps(out, indent=1))
    a.out.with_suffix(".md").write_text(md(out))
    print(md(out))


if __name__ == "__main__":
    main()
