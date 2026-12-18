"""Train the gradient-boosted model on the same random-exploration funnel logs as the LR.

    python backend/scripts/train_gbm.py --seed 21 --n-train 60000

Compares GBM (isotonic-calibrated) with logistic regression on the same chronological
validation split and writes reports/gbm_vs_lr.md, data/models/gbm.joblib and gbm.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score

sys.path.insert(0, str(Path(__file__).parent))
from tme.config import data_dir, repo_root  # noqa: E402
from tme.measurement.metrics import brier, ece  # noqa: E402
from tme.policies.gbm import sha256_file  # noqa: E402
from train_lr import collect  # noqa: E402


def metrics(p: np.ndarray, y: np.ndarray) -> dict[str, float]:
    return {
        "auc": float(roc_auc_score(y, p)),
        "log_loss": float(log_loss(y, p)),
        "brier": brier(p, y),
        "ece": ece(p, y),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=21)
    ap.add_argument("--n-train", type=int, default=60000)
    a = ap.parse_args()
    X, y, schema = collect(a.n_train, a.seed)
    n = len(y)
    cut = int(n * 0.8)
    Xtr, ytr, Xva, yva = X[:cut], y[:cut], X[cut:], y[cut:]

    def make() -> CalibratedClassifierCV:
        base = HistGradientBoostingClassifier(
            max_iter=200,
            learning_rate=0.06,
            max_leaf_nodes=15,
            min_samples_leaf=60,
            l2_regularization=1.0,
            random_state=a.seed,
        )
        return CalibratedClassifierCV(base, method="isotonic", cv=3)

    gbm = make().fit(Xtr, ytr)
    lr = LogisticRegression(alpha=10.0, max_iter=2000).fit(Xtr, ytr)
    m_gbm = metrics(gbm.predict_proba(Xva)[:, 1], yva)
    m_lr = metrics(lr.predict_proba(Xva)[:, 1], yva)
    final = make().fit(X, y)
    out = data_dir() / "models"
    out.mkdir(parents=True, exist_ok=True)
    blob = out / "gbm.joblib"
    joblib.dump(final, blob)
    (out / "gbm.json").write_text(
        json.dumps(
            {
                "sha256": sha256_file(blob),
                "schema": schema,
                "dim": int(X.shape[1]),
                "n_train": int(n),
                "metrics": m_gbm,
                "seed": a.seed,
            },
            indent=1,
        )
    )
    lines = [
        "# GBM vs logistic regression (offline, same validation split)",
        "",
        f"Command: `python backend/scripts/train_gbm.py --seed {a.seed} --n-train {a.n_train}`",
        "",
        f"{cut} train / {n - cut} validation rows from random-exploration funnel traffic.",
        "",
        "| Model | AUC | Log loss | Brier | ECE |",
        "|---|---|---|---|---|",
    ]
    for name, m in (("Logistic regression", m_lr), ("GBM + isotonic", m_gbm)):
        lines.append(
            f"| {name} | {m['auc']:.4f} | {m['log_loss']:.4f} | {m['brier']:.5f} | {m['ece']:.5f} |"
        )
    (repo_root() / "reports" / "gbm_vs_lr.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
