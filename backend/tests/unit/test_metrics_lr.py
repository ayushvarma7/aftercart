from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tests.helpers import ctx, make_engine
from tme.config import World
from tme.core.features import FeatureSpace
from tme.measurement.metrics import bootstrap_ci, brier, ece, paired_lift_ci, reliability, summarize
from tme.policies.logistic import LogisticPolicy


def test_bootstrap_ci_contains_mean_and_shrinks() -> None:
    rng = np.random.default_rng(0)
    x = rng.binomial(1, 0.1, 4000).astype(float)
    m, lo, hi = bootstrap_ci(x, seed=1)
    assert lo < m < hi and abs(m - 0.1) < 0.02
    _, lo2, hi2 = bootstrap_ci(np.tile(x, 4), seed=1)
    assert (hi2 - lo2) < (hi - lo)


def test_paired_lift() -> None:
    b = np.array([0.0, 1.0] * 500)
    a = b * 1.5
    point, lo, hi = paired_lift_ci(a, b, seed=2)
    assert point == pytest.approx(0.5) and lo <= 0.5 <= hi


def test_calibration_metrics() -> None:
    rng = np.random.default_rng(1)
    p = rng.uniform(0.01, 0.3, 20000)
    y = (rng.random(20000) < p).astype(float)
    assert ece(p, y) < 0.01
    assert brier(p, y) < brier(np.full_like(p, 0.5), y)
    rel = reliability(p, y, 5)
    assert len(rel) == 5 and rel[0]["mean_pred"] < rel[-1]["mean_pred"]


def test_summarize_revenue_split() -> None:
    df = pd.DataFrame(
        {
            "offer_id": ["a", "a", None],
            "outcome": ["accept", "ignore", "none"],
            "reward": [10.0, 0.0, 0.0],
            "retailer_share": [0.4, 0.4, 0.0],
            "explore": [False, True, False],
            "latency_ms": [1.0, 2.0, 3.0],
        }
    )
    s = summarize(df)
    assert s["rpt"] == pytest.approx(10 / 3)
    assert s["retailer_revenue_pt"] + s["platform_revenue_pt"] == pytest.approx(s["rpt"])
    assert s["show_nothing_rate"] == pytest.approx(1 / 3)


def test_logistic_policy_loads_and_scores(world: World, tmp_path: Path) -> None:
    fs = FeatureSpace(world)
    w = np.zeros(fs.dim)
    w[fs.index["v=ticketing|oc=parking"]] = 2.0
    path = tmp_path / "lr.json"
    path.write_text(json.dumps({"w": w.tolist(), "b": -3.0, "n_train": 10}))
    pol = LogisticPolicy(str(path))
    e = make_engine(world, {"logistic": pol})
    d = e.decide(ctx(e), "logistic")
    assert d.offer is not None and d.offer.id == "park_venue"
    assert pol.version() == "logistic@n=10"
    assert d.contributions and "parking" in str(d.contributions[0]["feature"])


def test_untrained_logistic_raises_but_engine_falls_back(world: World, tmp_path: Path) -> None:
    pol = LogisticPolicy(str(tmp_path / "missing.json"))
    assert not pol.ready
    e = make_engine(world, {"logistic": pol})
    assert e.decide(ctx(e), "logistic").fallback_used
