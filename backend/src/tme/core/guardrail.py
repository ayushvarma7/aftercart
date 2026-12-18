"""Checkout-conversion guardrail for cart and payment placements.

Showing something on the way to paying can distract the shopper into leaving. We track, per
(retailer, placement), how many offers were shown and how many checkouts were then abandoned,
with a Beta prior. The engine (a) subtracts the expected lost order margin from an offer's value
and (b) suppresses the placement when the estimated abandon rate exceeds the retailer's limit.
"""

from __future__ import annotations

import threading
from collections import defaultdict

GUARDED = ("cart", "payment")
PRIOR_ABANDON = 0.5  # pseudo-abandons
PRIOR_SHOWN = 100.0  # pseudo-shown, so the prior rate is 0.5%
MIN_SHOWN = 60  # do not suppress before this much evidence
ORDER_MARGIN = 0.12  # share of basket the retailer keeps as margin (used for the penalty)


class Guardrail:
    def __init__(self) -> None:
        self._mu = threading.Lock()
        self.enabled = True  # off only for the guardrail ablation in the funnel simulator
        self._shown: dict[tuple[str, str], int] = defaultdict(int)
        self._abandoned: dict[tuple[str, str], int] = defaultdict(int)

    def record_shown(self, retailer_id: str, placement: str) -> None:
        if placement in GUARDED:
            with self._mu:
                self._shown[(retailer_id, placement)] += 1

    def record_abandon(self, retailer_id: str, placement: str) -> None:
        if placement in GUARDED:
            with self._mu:
                self._abandoned[(retailer_id, placement)] += 1

    def rate(self, retailer_id: str, placement: str) -> float:
        with self._mu:
            k = (retailer_id, placement)
            return (self._abandoned[k] + PRIOR_ABANDON) / (self._shown[k] + PRIOR_SHOWN)

    def n_shown(self, retailer_id: str, placement: str) -> int:
        with self._mu:
            return self._shown[(retailer_id, placement)]

    def suppressed(self, retailer_id: str, placement: str, limit: float) -> bool:
        if not self.enabled or placement not in GUARDED:
            return False
        return (
            self.n_shown(retailer_id, placement) >= MIN_SHOWN
            and self.rate(retailer_id, placement) > limit
        )

    def penalty(self, retailer_id: str, placement: str, basket_value: float) -> float:
        """Expected order margin lost per offer shown at this placement."""
        if not self.enabled or placement not in GUARDED:
            return 0.0
        return self.rate(retailer_id, placement) * basket_value * ORDER_MARGIN

    def reset(self) -> None:
        with self._mu:
            self._shown.clear()
            self._abandoned.clear()

    def snapshot(self) -> dict[str, dict[str, float]]:
        with self._mu:
            keys = set(self._shown) | set(self._abandoned)
        return {
            f"{r}:{p}": {
                "shown": float(self._shown[(r, p)]),
                "abandoned": float(self._abandoned[(r, p)]),
                "rate": self.rate(r, p),
            }
            for r, p in sorted(keys)
        }
