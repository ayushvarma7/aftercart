"""Always-valid sequential testing (mixture sequential probability ratio test).

For paired differences d_i (treatment minus control on the same checkout context) we test
H0: mean(d) = 0 with a normal mixture over the effect size. The p-value
``p_n = min_{k<=n} 1 / Lambda_k`` stays valid however often you peek (Ville's inequality), and
the matching confidence sequence covers the true effect at every n simultaneously with
probability 1 - alpha. Variance is the running sample variance (a plug-in approximation that is
accurate once n is in the hundreds; the A/A test in the test suite measures the false-positive
rate empirically).
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class SeqState:
    n: int
    mean: float
    p: float  # always-valid p-value
    lo: float  # confidence sequence
    hi: float
    sd: float


class MSPRT:
    def __init__(self, alpha: float = 0.05, tau: float | None = None, min_n: int = 100) -> None:
        self.alpha = alpha
        self.tau = tau  # prior sd of the effect; default: half the observed sd
        self.min_n = min_n
        self.n = 0
        self._mean = 0.0
        self._m2 = 0.0
        self._pmin = 1.0

    def update(self, d: float) -> SeqState:
        self.n += 1
        delta = d - self._mean
        self._mean += delta / self.n
        self._m2 += delta * (d - self._mean)
        return self.state()

    def update_many(self, ds: list[float]) -> SeqState:
        for d in ds:
            self.update(d)
        return self.state()

    def state(self) -> SeqState:
        n = self.n
        var = self._m2 / (n - 1) if n > 1 else 0.0
        sd = math.sqrt(var)
        if n < self.min_n or var <= 0:
            return SeqState(n, self._mean, self._pmin, -math.inf, math.inf, sd)
        s2 = var
        t2 = (self.tau**2) if self.tau else 0.25 * var
        v = s2 + n * t2
        log_lam = 0.5 * math.log(s2 / v) + (n * n * t2 * self._mean**2) / (2.0 * s2 * v)
        self._pmin = min(self._pmin, math.exp(-min(log_lam, 700.0)))
        half = math.sqrt(
            (2.0 * s2 * v / (n * n * t2))
            * (math.log(math.sqrt(v / s2)) + math.log(1.0 / self.alpha))
        )
        return SeqState(n, self._mean, self._pmin, self._mean - half, self._mean + half, sd)
