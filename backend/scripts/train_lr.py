"""Train the logistic-regression policy on random-exploration logs and report calibration.

    python scripts/train_lr.py --seed 21 --n-train 30000

Training traffic: first N crowd contexts walked through every placement (cart, payment,
confirmation x2, order status) by the RANDOM policy (uniform exploration),
outcomes from the hidden rule (rule_v1). Evaluation traffic for the policy comparison is a
later, disjoint block of contexts.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score

from tme.config import data_dir, load_world, repo_root
from tme.core.engine import Engine
from tme.measurement.metrics import brier, ece, reliability
from tme.policies.logistic import LogisticPolicy
from tme_sim.funnel import FunnelConfig, FunnelRunner
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, load_crowd, make_engine


def collect(n: int, seed: int) -> tuple[np.ndarray, np.ndarray, str]:
    world = load_world()
    eng: Engine = make_engine(world, seed=seed)
    runner = CrowdRunner(eng, HiddenRule("rule_v1"), seed=seed)
    contexts = load_crowd(n)
    xs: list[np.ndarray] = []
    ys: list[int] = []
    orig = eng.feedback

    def capture(decision_id: str, outcome: str, **kw):  # type: ignore[no-untyped-def]
        p = eng.pending.get(decision_id)
        if p is not None:
            xs.append(p.x.copy())
            ys.append(int(outcome == "accept"))
        return orig(decision_id, outcome, **kw)

    eng.feedback = capture  # type: ignore[method-assign]
    # funnel traffic: every placement, two confirmation slots, uniform exploration
    FunnelRunner(runner, FunnelConfig(confirmation_slots=2, policy="random", guardrail=False)).run(
        contexts
    )
    return np.vstack(xs), np.array(ys), eng.features.schema_hash


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=21)
    ap.add_argument("--n-train", type=int, default=30000)
    ap.add_argument("--out", type=Path, default=data_dir() / "models" / "lr.json")
    ap.add_argument("--report", type=Path, default=repo_root() / "reports" / "lr_calibration.md")
    a = ap.parse_args()

    X, y, schema = collect(a.n_train, a.seed)
    n = len(y)
    cut = int(n * 0.8)
    Xtr, ytr, Xva, yva = X[:cut], y[:cut], X[cut:], y[cut:]
    best = None
    grid = {}
    for C in (0.03, 0.1, 0.3, 1.0, 3.0):
        m = LogisticRegression(alpha=1.0 / C, max_iter=2000)
        m.fit(Xtr, ytr)
        ll = log_loss(yva, m.predict_proba(Xva)[:, 1])
        grid[C] = ll
        if best is None or ll < best[0]:
            best = (ll, C)
    assert best is not None
    C = best[1]
    m = LogisticRegression(alpha=1.0 / C, max_iter=2000).fit(Xtr, ytr)
    pva = m.predict_proba(Xva)[:, 1]
    base = float(ytr.mean())
    metrics = {
        "n_train": int(cut),
        "n_val": int(n - cut),
        "C": C,
        "base_rate_train": base,
        "auc": float(roc_auc_score(yva, pva)),
        "log_loss": float(log_loss(yva, pva)),
        "brier": brier(pva, yva),
        "brier_base_rate": brier(np.full_like(pva, base), yva),
        "ece": ece(pva, yva),
        "seed": a.seed,
    }
    # refit on everything for serving
    final = LogisticRegression(alpha=1.0 / C, max_iter=2000).fit(X, y)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(
        json.dumps(
            {
                "w": final.coef_[0].tolist(),
                "b": float(final.intercept_[0]),
                "schema": schema,
                "checksum": LogisticPolicy.checksum(
                    final.coef_[0].tolist(), float(final.intercept_[0])
                ),
                "n_train": int(n),
                "C": C,
                "metrics": metrics,
            }
        )
    )
    rel = reliability(pva, yva, 10)
    lines = [
        "# Logistic regression calibration report",
        "",
        f"Command: `python backend/scripts/train_lr.py --seed {a.seed} --n-train {a.n_train}`",
        "",
        f"Training traffic: {a.n_train} crowd sessions across all placements under the random policy, hidden rule_v1. "
        f"Chronological split: {cut} train / {n - cut} validation. Regularization C chosen on "
        f"validation log loss "
        f"(grid: {', '.join(f'{k}: {v:.4f}' for k, v in grid.items())}).",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| AUC | {metrics['auc']:.4f} |",
        f"| Log loss | {metrics['log_loss']:.4f} |",
        f"| Brier | {metrics['brier']:.5f} |",
        f"| Brier of constant base rate | {metrics['brier_base_rate']:.5f} |",
        f"| ECE (10 equal-count bins) | {metrics['ece']:.5f} |",
        f"| Train base accept rate | {base:.4f} |",
        "",
        "## Reliability (equal-count bins, validation)",
        "",
        "| Bin | Mean predicted | Observed | n |",
        "|---|---|---|---|",
    ]
    for i, r in enumerate(rel, 1):
        lines.append(f"| {i} | {r['mean_pred']:.4f} | {r['obs_rate']:.4f} | {r['n']} |")
    a.report.parent.mkdir(parents=True, exist_ok=True)
    a.report.write_text("\n".join(lines) + "\n")
    print(json.dumps(metrics, indent=1))


if __name__ == "__main__":
    main()
