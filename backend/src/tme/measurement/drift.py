"""Model drift monitoring: population stability of predicted scores and live calibration.

PSI compares the score distribution of recent traffic against a reference window; the usual
reading is < 0.1 stable, 0.1 to 0.25 moderate shift, > 0.25 major shift. Calibration compares
predicted acceptance with the observed rate (expected calibration error, ECE).
"""

from __future__ import annotations

from typing import Any

import numpy as np

PSI_WARN, PSI_ALERT = 0.10, 0.25
ECE_WARN, ECE_ALERT = 0.02, 0.05


def psi(ref: np.ndarray, cur: np.ndarray, bins: int = 10) -> float:
    """Population stability index with quantile bins fixed on the reference window."""
    if len(ref) == 0 or len(cur) == 0:
        return 0.0
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(ref, edges)[0] / len(ref)
    c = np.histogram(cur, edges)[0] / len(cur)
    r, c = np.clip(r, 1e-4, None), np.clip(c, 1e-4, None)
    return float(np.sum((c - r) * np.log(c / r)))


def calibration(p: np.ndarray, y: np.ndarray, bins: int = 8) -> dict[str, Any]:
    if len(p) == 0:
        return {"bins": [], "ece": 0.0, "n": 0}
    edges = np.unique(np.quantile(p, np.linspace(0, 1, bins + 1)))
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, max(len(edges) - 2, 0))
    rows, ece = [], 0.0
    for b in range(max(len(edges) - 1, 1)):
        m = idx == b
        if not m.any():
            continue
        pm, ym = float(p[m].mean()), float(y[m].mean())
        rows.append({"predicted": pm, "observed": ym, "n": int(m.sum())})
        ece += m.mean() * abs(pm - ym)
    return {"bins": rows, "ece": float(ece), "n": int(len(p))}


def level(value: float, warn: float, alert: float) -> str:
    return "alert" if value > alert else "warn" if value > warn else "ok"


def report(
    scores: np.ndarray, p: np.ndarray, y: np.ndarray, tiers: list[str], min_n: int = 200
) -> dict[str, Any]:
    """`scores` are predicted p of shown offers in time order; `p`, `y` the (predicted, accepted)
    pairs that have feedback. The first half of `scores` is the reference."""
    half = len(scores) // 2
    if half < min_n:
        return {"ready": False, "needed": 2 * min_n, "have": int(len(scores))}
    value = psi(scores[:half], scores[half:])
    cal = calibration(p, y)
    non_primary = sum(1 for t in tiers if t != "primary") / max(len(tiers), 1)
    return {
        "ready": True,
        "psi": value,
        "psi_level": level(value, PSI_WARN, PSI_ALERT),
        "calibration": cal,
        "ece_level": level(cal["ece"], ECE_WARN, ECE_ALERT),
        "degraded_share": non_primary,
        "thresholds": {"psi": [PSI_WARN, PSI_ALERT], "ece": [ECE_WARN, ECE_ALERT]},
        "n_reference": half,
        "n_current": int(len(scores) - half),
    }
