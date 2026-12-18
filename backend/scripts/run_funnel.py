"""Funnel experiments: value of sequencing and of the abandonment guardrail (5 seeds).

    python backend/scripts/run_funnel.py --n 20000 --seeds 31 32 33 34 35

Each seed uses a fresh engine, the same held-out crowd block (offset 60000) and common random
numbers per (context, step), so configurations differ only in what the engine does.
Reports mean and 95% t-interval across seeds. Writes reports/funnel.json and reports/funnel.md.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy import stats

from tme.config import load_world, repo_root
from tme_sim.funnel import FunnelConfig, FunnelRunner, summarize
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, load_crowd, make_engine

CONFIGS: dict[str, FunnelConfig] = {
    "confirmation only (v1)": FunnelConfig(placements=("confirmation",)),
    "confirmation x3 sequence": FunnelConfig(placements=("confirmation",), confirmation_slots=3),
    "all placements, no guardrail": FunnelConfig(guardrail=False, confirmation_slots=3),
    "all placements, guardrail on": FunnelConfig(guardrail=True, confirmation_slots=3),
}
KEYS = ("revenue_per_session", "net_per_session", "abandon_rate", "offers_per_session")


def ci(xs: list[float]) -> tuple[float, float]:
    a = np.asarray(xs)
    if len(a) < 2:
        return float(a.mean()), 0.0
    half = float(stats.t.ppf(0.975, len(a) - 1) * a.std(ddof=1) / np.sqrt(len(a)))
    return float(a.mean()), half


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--offset", type=int, default=60000)
    ap.add_argument("--seeds", type=int, nargs="+", default=[31, 32, 33, 34, 35])
    ap.add_argument("--policy", default="lin_ts")
    a = ap.parse_args()
    contexts = load_crowd(a.n, a.offset)
    per: dict[str, list[dict[str, float]]] = {k: [] for k in CONFIGS}
    for seed in a.seeds:
        for name, cfg in CONFIGS.items():
            eng = make_engine(load_world(), seed=seed)
            cfg2 = FunnelConfig(cfg.placements, cfg.confirmation_slots, cfg.guardrail, a.policy)
            runner = CrowdRunner(eng, HiddenRule("rule_v1"), seed=seed)
            per[name].append(summarize(FunnelRunner(runner, cfg2).run(contexts)))
            print(seed, name, {k: round(per[name][-1][k], 3) for k in KEYS}, flush=True)
    out: dict[str, object] = {"n": a.n, "seeds": a.seeds, "policy": a.policy, "configs": {}}
    lines = [
        "# Funnel results",
        "",
        f"Command: `python backend/scripts/run_funnel.py --n {a.n} --seeds "
        f"{' '.join(map(str, a.seeds))} --policy {a.policy}`",
        "",
        f"{a.n} crowd sessions per seed, {len(a.seeds)} seeds, mean and 95% t-interval across "
        "seeds. Net = offer revenue minus the retailer margin lost on abandoned checkouts "
        "(12% of basket).",
        "",
        "| Configuration | Offer revenue / session | Net / session | Abandon rate | Offers shown |",
        "|---|---|---|---|---|",
    ]
    for name, runs in per.items():
        row = {k: ci([r[k] for r in runs]) for k in runs[0]}
        out["configs"][name] = {k: {"mean": m, "ci95": h} for k, (m, h) in row.items()}  # type: ignore[index]

        def f(k: str, d: int = 3, row: dict[str, tuple[float, float]] = row) -> str:
            return f"{row[k][0]:.{d}f} ± {row[k][1]:.{d}f}"

        lines.append(
            f"| {name} | {f('revenue_per_session')} | {f('net_per_session')} | "
            f"{f('abandon_rate', 4)} | {f('offers_per_session', 2)} |"
        )
    lines += ["", "## Accept rate by placement (per offer shown)", ""]
    lines += [
        "| Configuration | Cart | Payment | Confirmation | Order status |",
        "|---|---|---|---|---|",
    ]
    for name, runs in per.items():
        cells = [
            f"{np.mean([r['accept_' + p] for r in runs]):.4f}"
            for p in ("cart", "payment", "confirmation", "order_status")
        ]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    d = repo_root() / "reports"
    d.mkdir(exist_ok=True)
    (d / "funnel.json").write_text(json.dumps(out, indent=1))
    Path(d / "funnel.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
