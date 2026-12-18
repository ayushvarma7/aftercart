"""Epsilon-greedy over an online logistic model (SGD). Epsilon decays with updates."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from tme.config import Offer
from tme.policies.base import Choice, Mask, Policy, Scores, Vec
from tme.policies.logistic import sigmoid


class EpsilonGreedyPolicy(Policy):
    name = "eps_greedy"
    learns = True

    def __init__(
        self,
        dim: int,
        eps0: float = 0.2,
        decay: float = 0.002,
        eps_min: float = 0.02,
        lr: float = 0.03,
        l2: float = 1e-4,
        prior_rate: float = 0.04,
    ) -> None:
        super().__init__()
        self.dim = dim
        self.eps0, self.decay, self.eps_min = eps0, decay, eps_min
        self.lr, self.l2 = lr, l2
        self.w = np.zeros(dim)
        self.g2 = np.zeros(dim)
        self.b = math.log(prior_rate / (1 - prior_rate))

    def epsilon(self) -> float:
        return max(self.eps_min, self.eps0 / (1.0 + self.decay * self.n_updates))

    def score(self, X: Vec, offers: list[Offer], rng: np.random.Generator) -> Scores:
        p = sigmoid(X @ self.w + self.b)
        return Scores(p=p, std=np.zeros(len(offers)), p_decision=p)

    def choose(
        self,
        scores: Scores,
        ev_decision: Vec,
        mask: Mask,
        offers: list[Offer],
        rng: np.random.Generator,
    ) -> Choice:
        n = int(mask.sum())
        if n == 0:
            return Choice(None, 1.0)
        eps = self.epsilon()
        greedy = int(np.argmax(np.where(mask, ev_decision, -np.inf)))
        if rng.random() < eps:
            cand = np.flatnonzero(mask)
            pick = int(cand[rng.integers(len(cand))])
        else:
            pick = greedy
        prop = (1 - eps) + eps / n if pick == greedy else eps / n
        return Choice(pick, prop, pick != greedy)

    def update(self, x: Vec, offer: Offer, accepted: bool) -> None:
        with self.lock:
            p = float(sigmoid(np.array([x @ self.w + self.b]))[0])
            err = p - (1.0 if accepted else 0.0)
            g = err * x + self.l2 * self.w
            self.w -= self.lr * g
            self.b -= self.lr * err
            self.n_updates += 1

    def contributions(self, x: Vec) -> Vec | None:
        return np.asarray(self.w * x)

    def version(self) -> str:
        return f"eps_greedy#{self.n_updates} (eps={self.epsilon():.3f})"

    def state_dict(self) -> dict[str, Any]:
        return {"n_updates": self.n_updates, "w": self.w, "g2": self.g2, "b": self.b}

    def load_state_dict(self, state: dict[str, Any]) -> None:
        self.n_updates = int(state.get("n_updates", 0))
        self.w = np.asarray(state["w"], dtype=np.float64)
        self.g2 = np.asarray(state["g2"], dtype=np.float64)
        self.b = float(state["b"])
