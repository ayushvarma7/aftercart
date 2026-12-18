"""Business + guardrail metrics and confidence intervals over decision logs."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def bootstrap_ci(
    x: np.ndarray[Any, Any], B: int = 400, seed: int = 0, alpha: float = 0.05
) -> tuple[float, float, float]:
    """Mean with percentile bootstrap CI."""
    x = np.asarray(x, dtype=float)
    if len(x) == 0:
        return 0.0, 0.0, 0.0
    rng = np.random.default_rng(seed)
    means = np.empty(B)
    for b in range(B):
        means[b] = x[rng.integers(0, len(x), len(x))].mean()
    return (
        float(x.mean()),
        float(np.percentile(means, 100 * alpha / 2)),
        float(np.percentile(means, 100 * (1 - alpha / 2))),
    )


def paired_lift_ci(
    a: np.ndarray[Any, Any], b: np.ndarray[Any, Any], B: int = 400, seed: int = 0
) -> tuple[float, float, float]:
    """Relative lift of mean(a) over mean(b) with a paired bootstrap (same contexts)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = len(a)
    rng = np.random.default_rng(seed)
    lifts = np.empty(B)
    for i in range(B):
        idx = rng.integers(0, n, n)
        mb = b[idx].mean()
        lifts[i] = (a[idx].mean() / mb - 1.0) if mb > 0 else 0.0
    mb0 = b.mean()
    point = (a.mean() / mb0 - 1.0) if mb0 > 0 else 0.0
    return float(point), float(np.percentile(lifts, 2.5)), float(np.percentile(lifts, 97.5))


def summarize(df: pd.DataFrame) -> dict[str, Any]:
    n = len(df)
    shown = df["offer_id"].notna()
    accept = df["outcome"] == "accept"
    rev = df["reward"]
    return {
        "n": n,
        "accept_rate": float(accept.mean()) if n else 0.0,
        "accept_rate_when_shown": float(accept[shown].mean()) if shown.any() else 0.0,
        "dismiss_rate": float((df["outcome"] == "dismiss").mean()) if n else 0.0,
        "show_nothing_rate": float((~shown).mean()) if n else 0.0,
        "explore_share": float(df["explore"].mean()) if n else 0.0,
        "rpt": float(rev.mean()) if n else 0.0,
        "retailer_revenue_pt": float((rev * df["retailer_share"]).mean()) if n else 0.0,
        "platform_revenue_pt": float((rev * (1 - df["retailer_share"])).mean()) if n else 0.0,
        "p50_ms": float(df["latency_ms"].quantile(0.5)) if n else 0.0,
        "p95_ms": float(df["latency_ms"].quantile(0.95)) if n else 0.0,
        "p99_ms": float(df["latency_ms"].quantile(0.99)) if n else 0.0,
    }


def brier(p: np.ndarray[Any, Any], y: np.ndarray[Any, Any]) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def reliability(
    p: np.ndarray[Any, Any], y: np.ndarray[Any, Any], bins: int = 10
) -> list[dict[str, float]]:
    """Equal-count reliability bins (accept rates are low, so equal-width bins are mostly empty)."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    order = np.argsort(p)
    out = []
    for chunk in np.array_split(order, bins):
        if len(chunk) == 0:
            continue
        out.append(
            {
                "mean_pred": float(p[chunk].mean()),
                "obs_rate": float(y[chunk].mean()),
                "n": len(chunk),
            }
        )
    return out


def ece(p: np.ndarray[Any, Any], y: np.ndarray[Any, Any], bins: int = 10) -> float:
    rel = reliability(p, y, bins)
    n = sum(r["n"] for r in rel)
    return float(sum(r["n"] / n * abs(r["mean_pred"] - r["obs_rate"]) for r in rel))
