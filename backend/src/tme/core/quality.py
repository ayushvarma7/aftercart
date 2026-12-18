"""Offer quality: how shoppers react to an offer, used as a multiplier in the auction.

Rank value = P(accept) x bid x quality. Quality is below 1 for offers that people dismiss or
abandon checkout over, so a high bid cannot buy its way past an offer shoppers dislike. It is
estimated from live feedback with a prior, so a new campaign starts at the average.
"""

from __future__ import annotations

import threading
from collections import defaultdict

import numpy as np

PRIOR_BAD = 1.5
PRIOR_N = 10.0
BAD = ("dismiss", "abandon")


class QualityTracker:
    def __init__(self) -> None:
        self._mu = threading.Lock()
        self._n: dict[str, int] = defaultdict(int)
        self._bad: dict[str, int] = defaultdict(int)

    def record(self, offer_id: str, outcome: str) -> None:
        with self._mu:
            self._n[offer_id] += 1
            if outcome in BAD:
                self._bad[offer_id] += 1

    def bad_rate(self, offer_id: str) -> float:
        with self._mu:
            return (self._bad[offer_id] + PRIOR_BAD) / (self._n[offer_id] + PRIOR_N)

    def quality(self, offer_id: str) -> float:
        return float(np.clip(1.15 - 1.5 * self.bad_rate(offer_id), 0.5, 1.0))

    def vector(self, offer_ids: list[str]) -> np.ndarray:
        return np.array([self.quality(i) for i in offer_ids])

    def n(self, offer_id: str) -> int:
        with self._mu:
            return self._n[offer_id]
