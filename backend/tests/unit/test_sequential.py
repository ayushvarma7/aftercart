from __future__ import annotations

import numpy as np

from tme.measurement.sequential import MSPRT


def zero_inflated(rng: np.random.Generator, n: int, rate: float, value: float = 12.0) -> np.ndarray:
    return (rng.random(n) < rate) * value


def stream(seed: int, n: int, lift: float) -> MSPRT:
    rng = np.random.default_rng(seed)
    a = zero_inflated(rng, n, 0.05)
    b = zero_inflated(rng, n, 0.05 * (1 + lift))
    t = MSPRT(alpha=0.05)
    for d in b - a:
        t.update(float(d))
    return t


def test_aa_false_positive_rate_is_controlled_even_with_continuous_peeking() -> None:
    """400 A/A streams, peeking after every observation: crossings must stay near alpha."""
    crossed = 0
    for seed in range(400):
        rng = np.random.default_rng(seed)
        t = MSPRT(alpha=0.05)
        hit = False
        for d in zero_inflated(rng, 3000, 0.05) - zero_inflated(rng, 3000, 0.05):
            if t.update(float(d)).p < 0.05:
                hit = True
                break
        crossed += hit
    assert crossed / 400 <= 0.07  # nominal 0.05, small slack for the plug-in variance


def test_real_lift_is_detected_and_confidence_sequence_covers_it() -> None:
    wins, cover = 0, 0
    for seed in range(40):
        t = stream(seed, 12000, lift=0.5)
        s = t.state()
        wins += s.p < 0.05
        cover += s.lo <= 0.05 * 0.5 * 12.0 <= s.hi
    assert wins >= 36
    assert cover >= 36


def test_p_value_never_increases_and_is_in_unit_interval() -> None:
    rng = np.random.default_rng(0)
    t = MSPRT()
    prev = 1.0
    for d in rng.normal(0.02, 1.0, 2000):
        p = t.update(float(d)).p
        assert 0.0 <= p <= prev + 1e-12
        prev = p


def test_not_enough_data_gives_no_claim() -> None:
    t = MSPRT(min_n=100)
    s = t.update_many([1.0] * 50)
    assert s.p == 1.0 and s.lo == -float("inf")
