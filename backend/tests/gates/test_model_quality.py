"""Model-quality gate (PROPOSAL section 8). Fixed seed, 20k held-out crowd checkouts.

Thresholds: learned policies must beat random AND popularity with non-overlapping 95% CIs.
The LR Brier threshold was set after the v2 retrain on funnel traffic (0.03259) with ~4% slack.
"""

from __future__ import annotations

import json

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

BRIER_MAX = 0.0340
N, OFFSET, SEED = 20_000, 60_000, 31


@pytest.fixture(scope="module")
def results() -> dict[str, tuple[float, float, float]]:
    ctx = load_crowd(N, OFFSET)
    out = {}
    for pol in ("random", "popularity", "logistic", "lin_ts"):
        eng = make_engine(load_world(), seed=SEED)
        df = CrowdRunner(eng, HiddenRule("rule_v1"), seed=SEED).run(ctx, pol)
        out[pol] = bootstrap_ci(df["reward"].to_numpy(), seed=1)
    return out


@pytest.mark.parametrize("learned", ["logistic", "lin_ts"])
@pytest.mark.parametrize("baseline", ["random", "popularity"])
def test_learned_policy_beats_baseline_with_nonoverlapping_cis(
    results: dict[str, tuple[float, float, float]], learned: str, baseline: str
) -> None:
    _, lo, _ = results[learned]
    _, _, hi = results[baseline]
    assert lo > hi, f"{learned} lower CI {lo:.3f} must exceed {baseline} upper CI {hi:.3f}"


def test_lr_brier_within_threshold_and_better_than_base_rate() -> None:
    m = json.loads((data_dir() / "models" / "lr.json").read_text())["metrics"]
    assert m["brier"] <= BRIER_MAX
    assert m["brier"] < m["brier_base_rate"]
