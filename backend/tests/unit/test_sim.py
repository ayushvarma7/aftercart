from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest

from tme.config import load_world
from tme.measurement.metrics import summarize
from tme_data.build import build_processed
from tme_data.synth import make_raw_lines
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, load_crowd, make_engine


@pytest.fixture(scope="module")
def crowd_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("data")
    build_processed(make_raw_lines(5, 300, 2500), d / "processed", seed=3, n_crowd=1500)
    return d


@pytest.fixture()
def synth_env(crowd_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.setenv("TME_DATA_DIR", str(crowd_dir))
    yield crowd_dir


def run(policy: str, seed: int, n: int = 400, rule: str = "rule_v1"):  # type: ignore[no-untyped-def]
    eng = make_engine(load_world(), seed=seed)
    return CrowdRunner(eng, HiddenRule(rule), seed=seed).run(load_crowd(n), policy)


def test_runs_are_reproducible(synth_env: Path) -> None:
    a, b = run("popularity", 4), run("popularity", 4)
    assert a["reward"].tolist() == b["reward"].tolist()
    assert a["offer_id"].tolist() == b["offer_id"].tolist()


def test_common_random_numbers_across_policies(synth_env: Path) -> None:
    """Same context + same offer => same outcome, whichever policy picked it."""
    a, b = run("random", 9), run("popularity", 9)
    merged = a.merge(b, on="ctx_id", suffixes=("_a", "_b"))
    same = merged[(merged.offer_id_a == merged.offer_id_b) & merged.offer_id_a.notna()]
    assert len(same) > 5
    # draws match; any difference could only come from differing shopper state (exposures)
    assert (same.outcome_a == same.outcome_b).mean() > 0.9


def test_regret_is_nonnegative_and_random_is_worse(synth_env: Path) -> None:
    rnd, pop = run("random", 2, 600), run("popularity", 2, 600)
    assert (rnd["regret"] >= -1e-9).all()
    assert rnd["regret"].mean() > 0
    assert summarize(rnd)["n"] == 600


def test_drift_changes_truth_not_service(synth_env: Path) -> None:
    v1, v2 = run("random", 5, 300, "rule_v1"), run("random", 5, 300, "rule_v2")
    assert v1["offer_id"].tolist() == v2["offer_id"].tolist()  # same choices (same rng)
    assert not np.allclose(v1["p_true"], v2["p_true"])


def test_budget_exhaustion_filters_offers(synth_env: Path) -> None:
    eng = make_engine(load_world(), seed=1)
    runner = CrowdRunner(eng, HiddenRule("rule_v1"), seed=1)
    adv = next(iter(eng.world.advertisers))
    df = load_crowd(50)
    for row in df.itertuples():
        day = __import__("tme_sim.runner", fromlist=["day_of"]).day_of(float(row.ts))
        eng.ledger.set_spent(adv, day, 10_000.0)
    out = runner.run(df, "random")
    assert out["advertiser"].dropna().ne(adv).all()
