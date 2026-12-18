import numpy as np

from tme.measurement.ope import (
    ab_test,
    dr,
    effective_sample_size,
    estimate_all,
    ips,
    required_n_per_arm,
    snips,
)


def toy(n: int, seed: int = 0):
    """Two arms with true means 0.2 and 0.6; logging picks arm 1 with prob 0.25."""
    rng = np.random.default_rng(seed)
    a = (rng.random(n) < 0.25).astype(int)
    pb = np.where(a == 1, 0.25, 0.75)
    mu = np.array([0.2, 0.6])
    r = (rng.random(n) < mu[a]).astype(float)
    return a, pb, r, mu


def test_ips_snips_dr_recover_target_value() -> None:
    a, pb, r, mu = toy(200_000)
    # target: always arm 1, true value 0.6
    w = (a == 1) / pb
    assert abs(ips(r, w) - 0.6) < 0.02
    assert abs(snips(r, w) - 0.6) < 0.02
    q_log, q_tgt = mu[a], np.full(len(a), 0.6)
    assert abs(dr(r, w, q_log, q_tgt) - 0.6) < 0.01


def test_dr_with_perfect_model_has_lower_variance_than_ips() -> None:
    a, pb, r, mu = toy(2000, seed=1)
    w = (a == 1) / pb
    q_log, q_tgt = mu[a], np.full(len(a), 0.6)
    e = estimate_all(r, w, q_log, q_tgt, n_boot=200)
    assert (e["dr"]["hi"] - e["dr"]["lo"]) < (e["ips"]["hi"] - e["ips"]["lo"])


def test_target_equal_to_logging_policy_gives_weights_of_one() -> None:
    a, pb, r, _ = toy(1000)
    w = pb / pb
    assert np.isclose(ips(r, w), r.mean())
    assert effective_sample_size(w) == 1000


def test_ess_shrinks_with_skewed_weights() -> None:
    w = np.array([10.0, 0.0, 0.0, 0.0])
    assert effective_sample_size(w) == 1.0


def test_ab_detects_a_real_effect_and_not_a_null() -> None:
    rng = np.random.default_rng(3)
    a = rng.normal(1.0, 2.0, 20_000)
    b = rng.normal(1.2, 2.0, 20_000)
    res = ab_test(a, b)
    assert res.significant and res.lo > 0
    null = ab_test(a, rng.normal(1.0, 2.0, 20_000))
    assert not null.significant
    # MDE at this n is smaller than the effect we planted, which is why we detected it
    assert res.mde < 0.2


def test_required_n_roundtrips_with_mde() -> None:
    n = required_n_per_arm(sd=2.0, mde=0.1)
    rng = np.random.default_rng(0)
    res = ab_test(rng.normal(0, 2, n), rng.normal(0, 2, n))
    assert abs(res.mde - 0.1) < 0.01
