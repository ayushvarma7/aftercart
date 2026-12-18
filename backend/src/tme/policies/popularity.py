"""Baseline: context-free popularity. Ranks by smoothed global accept rate x payout."""

from __future__ import annotations

from typing import Any

import numpy as np

from tme.config import Offer
from tme.policies.base import Policy, Scores, Vec


class PopularityPolicy(Policy):
    name = "popularity"
    learns = True
    uses_shopper_layer = False

    def __init__(self, prior_n: float = 20.0, prior_rate: float = 0.05) -> None:
        super().__init__()
        self.prior_n = prior_n
        self.prior_rate = prior_rate
        self.accepts: dict[str, float] = {}
        self.shows: dict[str, float] = {}

    def rate(self, offer_id: str) -> float:
        a = self.accepts.get(offer_id, 0.0) + self.prior_rate * self.prior_n
        n = self.shows.get(offer_id, 0.0) + self.prior_n
        return a / n

    def score(self, X: Vec, offers: list[Offer], rng: np.random.Generator) -> Scores:
        p = np.array([self.rate(o.id) for o in offers])
        n = np.array([self.shows.get(o.id, 0.0) + self.prior_n for o in offers])
        std = np.sqrt(p * (1 - p) / (n + 1))
        return Scores(p=p, std=std, p_decision=p)

    def update(self, x: Vec, offer: Offer, accepted: bool) -> None:
        with self.lock:
            self.shows[offer.id] = self.shows.get(offer.id, 0.0) + 1.0
            if accepted:
                self.accepts[offer.id] = self.accepts.get(offer.id, 0.0) + 1.0
            self.n_updates += 1

    def state_dict(self) -> dict[str, Any]:
        return {"n_updates": self.n_updates, "accepts": self.accepts, "shows": self.shows}

    def load_state_dict(self, state: dict[str, Any]) -> None:
        self.n_updates = int(state.get("n_updates", 0))
        self.accepts = dict(state.get("accepts", {}))
        self.shows = dict(state.get("shows", {}))
