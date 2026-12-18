"""Same seed, same traffic, identical results (needed for comparable experiments)."""

from __future__ import annotations

import numpy as np
import pytest

from tme.config import data_dir, load_world
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, load_crowd, make_engine

pytestmark = pytest.mark.skipif(
    not (data_dir() / "processed" / "personas.json").exists(), reason="run `make data` first"
)


def run(seed: int, policy: str) -> np.ndarray:
    ctx = load_crowd(1500, 60_000)
    eng = make_engine(load_world(), seed=seed)
    df = CrowdRunner(eng, HiddenRule("rule_v1"), seed=seed).run(ctx, policy)
    return df["reward"].to_numpy()


@pytest.mark.parametrize("policy", ["popularity", "logistic", "lin_ts"])
def test_same_seed_gives_identical_results(policy: str) -> None:
    assert np.array_equal(run(5, policy), run(5, policy))


def test_different_seeds_differ() -> None:
    assert not np.array_equal(run(5, "lin_ts"), run(6, "lin_ts"))
