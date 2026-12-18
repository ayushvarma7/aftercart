"""Model-quality gate (PROPOSAL section 8). Fixed seed, 20k held-out crowd checkouts.

Thresholds: learned policies must beat random AND popularity: the 95% bootstrap CI of the paired
per-checkout reward difference (same shoppers, same hidden-rule draws) must exclude zero. v2 moved
from non-overlapping marginal CIs to the paired test: the marginal CIs of two policies facing the
same shoppers are wide because shopper variance is shared, which the paired difference removes.
The LR Brier threshold was set after the v2 retrain on funnel traffic (0.0430, with creative optimization on) with ~5% slack.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from tme.config import data_dir, load_world
from tme.measurement.metrics import bootstrap_ci
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, load_crowd, make_engine

pytestmark = [
    pytest.mark.gate,
    pytest.mark.skipif(
        not (data_dir() / "models" / "lr.json").exists(), reason="run `make data train` first"
    ),
]

BRIER_MAX = 0.0450
N, OFFSET, SEED = 20_000, 60_000, 31


@pytest.fixture(scope="module")
def results() -> dict[str, np.ndarray]:
    ctx = load_crowd(N, OFFSET)
    out = {}
    for pol in ("random", "popularity", "logistic", "lin_ts"):
        eng = make_engine(load_world(), seed=SEED)
        df = CrowdRunner(eng, HiddenRule("rule_v1"), seed=SEED).run(ctx, pol)
        out[pol] = df["reward"].to_numpy()
    return out


@pytest.mark.parametrize("learned", ["logistic", "lin_ts"])
@pytest.mark.parametrize("baseline", ["random", "popularity"])
def test_learned_policy_beats_baseline_with_paired_ci(
    results: dict[str, np.ndarray], learned: str, baseline: str
) -> None:
    diff = results[learned] - results[baseline]
    mean, lo, _ = bootstrap_ci(diff, seed=1)
    assert lo > 0, f"{learned} - {baseline}: mean {mean:.3f}, paired CI lower bound {lo:.3f} <= 0"


def test_lr_brier_within_threshold_and_better_than_base_rate() -> None:
    m = json.loads((data_dir() / "models" / "lr.json").read_text())["metrics"]
    assert m["brier"] <= BRIER_MAX
    assert m["brier"] < m["brier_base_rate"]
