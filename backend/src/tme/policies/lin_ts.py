"""Linear Thompson sampling on the logit scale (online Laplace approximation), with discounting.

Model: P(accept | x) = sigmoid(theta . x). The posterior over theta is approximated by a
Gaussian N(theta_hat, v^2 A^-1). Each decision samples theta~ from the posterior and ranks arms by
sigmoid(theta~ . x) * payout. An update does one Newton step with the new datum's curvature
h = p(1-p), the standard online-logistic Thompson sampling recipe (Chapelle & Li, 2011).

Discount (< 1) forgets old evidence: A <- lambda I + gamma (A - lambda I) each update, so the
policy can track drift. The inverse is maintained by Sherman-Morrison and recomputed exactly every
``refresh`` updates (the decay between refreshes is approximated); the sampling factor is
refreshed on the same schedule.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

import numpy as np

from tme.config import Offer
from tme.policies.base import Policy, Scores, Vec
from tme.policies.logistic import sigmoid


class LinTSPolicy(Policy):
    name = "lin_ts"
    learns = True

    def __init__(
        self,
        dim: int,
        discount: float = 1.0,
        v: float = 0.5,
        l2: float = 1.0,
        prior_rate: float = 0.04,
        n_samples: int = 32,
        refresh: int = 10,
        warm_start: bool = False,
        temper: float = 1.0,
    ) -> None:
        super().__init__()
        self.dim, self.discount, self.v, self.l2 = dim, discount, v, l2
        self.n_samples, self.refresh = n_samples, refresh
        self.warm = False
        self.temper = temper  # likelihood^temper: damps single-event jumps
        self.theta = np.zeros(dim)
        self.theta[0] = math.log(prior_rate / (1 - prior_rate))  # feature 0 is the bias
        if warm_start:
            self._warm()
        self.A = l2 * np.eye(dim)
        self.Ainv = np.eye(dim) / l2
        self.L = np.eye(dim) / math.sqrt(l2)
        self.last_update = 0.0

    def _warm(self) -> None:
        """Use the offline logistic model as the prior mean (posterior still adapts online)."""
        from tme.policies.logistic import LogisticPolicy

        lr = LogisticPolicy()
        if lr.w is not None and len(lr.w) == self.dim:
            self.theta = lr.w.copy()
            self.theta[0] += lr.b
            self.warm = True

    # ---- posterior helpers
    def _logit_var(self, X: Vec) -> Vec:
        return np.asarray(np.einsum("ij,jk,ik->i", X, self.Ainv, X) * self.v**2)

    def score(self, X: Vec, offers: list[Offer], rng: np.random.Generator) -> Scores:
        m = X @ self.theta
        var = np.maximum(self._logit_var(X), 0.0)
        p = sigmoid(m / np.sqrt(1.0 + math.pi * var / 8.0))  # E[sigmoid] under the posterior
        std = p * (1 - p) * np.sqrt(var)
        Z = rng.standard_normal((self.n_samples, self.dim))
        thetas = self.theta[None, :] + self.v * (Z @ self.L.T)
        samples = sigmoid(thetas @ X.T)  # (M, n)
        return Scores(p=p, std=std, p_decision=samples[0], p_samples=samples)

    def update(self, x: Vec, offer: Offer, accepted: bool) -> None:
        with self.lock:
            y = 1.0 if accepted else 0.0
            p = float(sigmoid(np.array([x @ self.theta]))[0])
            h = max(p * (1 - p), 1e-3) * self.temper
            if self.discount < 1.0:
                self.A = self.l2 * np.eye(self.dim) + self.discount * (
                    self.A - self.l2 * np.eye(self.dim)
                )
                self.Ainv = self.Ainv / self.discount  # approx between exact refreshes
            self.A += h * np.outer(x, x)
            ax = self.Ainv @ x
            denom = 1.0 + h * float(x @ ax)
            self.Ainv -= (h / denom) * np.outer(ax, ax)
            self.theta = self.theta - (self.Ainv @ x) * (p - y) * self.temper
            self.n_updates += 1
            self.last_update = datetime.now(UTC).timestamp()
            if self.n_updates % self.refresh == 0:
                self._refresh()

    def _refresh(self) -> None:
        self.Ainv = np.linalg.inv(self.A)
        self.Ainv = (self.Ainv + self.Ainv.T) / 2.0
        try:
            self.L = np.linalg.cholesky(self.Ainv)
        except np.linalg.LinAlgError:
            self.L = np.linalg.cholesky(self.Ainv + 1e-6 * np.eye(self.dim))

    def contributions(self, x: Vec) -> Vec | None:
        return np.asarray(self.theta * x)

    def version(self) -> str:
        ts = (
            datetime.fromtimestamp(self.last_update, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            if self.last_update
            else "prior"
        )
        return f"{self.name}@{ts}#{self.n_updates}"

    def state_dict(self) -> dict[str, Any]:
        return {
            "n_updates": self.n_updates,
            "theta": self.theta,
            "A": self.A,
            "last_update": self.last_update,
        }

    def load_state_dict(self, state: dict[str, Any]) -> None:
        self.n_updates = int(state.get("n_updates", 0))
        self.theta = np.asarray(state["theta"], dtype=np.float64)
        self.A = np.asarray(state["A"], dtype=np.float64)
        self.last_update = float(state.get("last_update", 0.0))
        self._refresh()
