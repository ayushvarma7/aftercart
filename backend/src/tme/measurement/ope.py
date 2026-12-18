"""Off-policy evaluation (IPS, SNIPS, DR) and a two-arm A/B harness.

Pure numpy; nothing here knows about the simulator.

Setting: a logging policy pi_b chose action a_i in context x_i, logged its propensity
pi_b(a_i|x_i) and observed reward r_i. We want the value of a target policy pi_e:
V(pi_e) = E_x E_{a~pi_e}[r(x,a)].

  IPS   = mean(w_i r_i),                       w_i = pi_e(a_i|x_i) / pi_b(a_i|x_i)
  SNIPS = sum(w_i r_i) / sum(w_i)
  DR    = mean( q_e(x_i) + w_i (r_i - q(x_i, a_i)) ),  q_e(x) = sum_a pi_e(a|x) q(x,a)
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import NormalDist
from typing import Any

import numpy as np

Arr = np.ndarray[Any, Any]


def ips(r: Arr, w: Arr) -> float:
    return float(np.mean(w * r))


def snips(r: Arr, w: Arr) -> float:
    s = float(np.sum(w))
    return float(np.sum(w * r) / s) if s > 0 else 0.0


def dr(r: Arr, w: Arr, q_logged: Arr, q_target: Arr) -> float:
    return float(np.mean(q_target + w * (r - q_logged)))


def estimate_all(
    r: Arr,
    w: Arr,
    q_logged: Arr | None = None,
    q_target: Arr | None = None,
    n_boot: int = 300,
    seed: int = 0,
    alpha: float = 0.05,
) -> dict[str, dict[str, float]]:
    """Point estimates with percentile-bootstrap CIs over logged rows."""
    r, w = np.asarray(r, float), np.asarray(w, float)
    fns: dict[str, Any] = {"ips": lambda i: ips(r[i], w[i]), "snips": lambda i: snips(r[i], w[i])}
    if q_logged is not None and q_target is not None:
        ql, qt = np.asarray(q_logged, float), np.asarray(q_target, float)
        fns["dr"] = lambda i: dr(r[i], w[i], ql[i], qt[i])
    n = len(r)
    rng = np.random.default_rng(seed)
    idx = [rng.integers(0, n, n) for _ in range(n_boot)]
    out: dict[str, dict[str, float]] = {}
    for name, fn in fns.items():
        point = float(fn(np.arange(n)))
        boots = np.array([fn(i) for i in idx])
        lo, hi = np.quantile(boots, [alpha / 2, 1 - alpha / 2])
        out[name] = {"mean": point, "lo": float(lo), "hi": float(hi)}
    return out


def effective_sample_size(w: Arr) -> float:
    s = float(np.sum(w))
    return float(s * s / np.sum(w * w)) if s > 0 else 0.0


# ---------------------------------------------------------------- A/B harness


@dataclass
class ABResult:
    n_a: int
    n_b: int
    mean_a: float
    mean_b: float
    diff: float
    lo: float
    hi: float
    p_value: float
    mde: float  # minimum detectable effect at the achieved n, given alpha and power
    significant: bool

    def to_dict(self) -> dict[str, float | int | bool]:
        return dict(self.__dict__)


def ab_test(a: Arr, b: Arr, alpha: float = 0.05, power: float = 0.8) -> ABResult:
    """Two-sided Welch z-test on per-checkout reward; B minus A."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    na, nb = len(a), len(b)
    se = float(np.sqrt(a.var(ddof=1) / na + b.var(ddof=1) / nb))
    diff = float(b.mean() - a.mean())
    nd = NormalDist()
    z = nd.inv_cdf(1 - alpha / 2)
    p = 2 * (1 - nd.cdf(abs(diff) / se)) if se > 0 else 1.0
    mde = (z + nd.inv_cdf(power)) * se
    return ABResult(
        na,
        nb,
        float(a.mean()),
        float(b.mean()),
        diff,
        diff - z * se,
        diff + z * se,
        p,
        mde,
        p < alpha,
    )


def required_n_per_arm(sd: float, mde: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Checkouts needed per arm to detect an absolute lift of `mde` on a metric with std `sd`."""
    nd = NormalDist()
    z = nd.inv_cdf(1 - alpha / 2) + nd.inv_cdf(power)
    return int(np.ceil(2 * (z * sd / mde) ** 2))
