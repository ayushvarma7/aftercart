"""Baseline: uniformly random eligible offer (ignores floor, never shows nothing)."""

from __future__ import annotations

import numpy as np

from tme.config import Offer
from tme.policies.base import Choice, Mask, Policy, Scores, Vec


class RandomPolicy(Policy):
    name = "random"
    uses_shopper_layer = False

    def score(self, X: Vec, offers: list[Offer], rng: np.random.Generator) -> Scores:
        n = len(offers)
        p = np.full(n, 0.05)
        return Scores(p=p, std=np.zeros(n), p_decision=p)

    def choose(
        self,
        scores: Scores,
        ev_decision: Vec,
        mask: Mask,
        offers: list[Offer],
        rng: np.random.Generator,
    ) -> Choice:
        n = len(offers)
        if n == 0:
            return Choice(None, 1.0)
        return Choice(int(rng.integers(n)), 1.0 / n, True)
