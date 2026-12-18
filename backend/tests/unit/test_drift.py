from __future__ import annotations

import numpy as np

from tme.measurement.drift import calibration, level, psi, report


def test_psi_is_near_zero_for_same_distribution_and_large_after_a_shift() -> None:
    rng = np.random.default_rng(0)
    a = rng.beta(2, 20, 5000)
    assert psi(a, rng.beta(2, 20, 5000)) < 0.05
    assert psi(a, rng.beta(6, 20, 5000)) > 0.25


def test_calibration_detects_overconfidence() -> None:
    rng = np.random.default_rng(1)
    p = rng.uniform(0.02, 0.3, 20000)
    good = calibration(p, (rng.random(20000) < p).astype(float))
    bad = calibration(p, (rng.random(20000) < p / 2).astype(float))
    assert good["ece"] < 0.01 < 0.02 < bad["ece"]
    assert level(bad["ece"], 0.02, 0.05) in ("warn", "alert")


def test_report_waits_for_enough_data() -> None:
    r = report(np.ones(10), np.ones(5), np.ones(5), ["primary"] * 5)
    assert r["ready"] is False
