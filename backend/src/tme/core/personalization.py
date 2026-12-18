"""Per-shopper layer: affinity (learned from this shopper's responses) and fatigue.

It adjusts the logit of any learning policy's P(accept) for this shopper only, so one
shopper's behavior is felt immediately without waiting for the global model to move.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from tme.config import Offer
from tme.core.context import ShopperHistory

# Learning rule: a per-shopper residual on the logit. A response moves affinity by
# k * (outcome - predicted probability), so ignoring an offer the shopper was never likely to take
# barely moves anything, while an accept (a surprise) moves it a lot. "Not relevant" is an explicit
# negative signal and gets a fixed push.
K_OFFER, K_TAG = 0.9, 0.5
DISMISS_OFFER, DISMISS_TAG = -1.2, -0.6


@dataclass
class ShopperLayer:
    w_offer: float = 0.5
    w_tag: float = 0.3
    fatigue_per_exposure: float = 0.02
    fatigue_cap: int = 6

    def parts(self, hist: ShopperHistory, offer: Offer) -> dict[str, float]:
        aff = hist.affinity
        a_offer = aff.get(f"offer:{offer.id}", 0.0)
        tag_vals = [aff.get(f"tag:{t}", 0.0) for t in offer.tags]
        a_tag = sum(tag_vals) / len(tag_vals) if tag_vals else 0.0
        fatigue = -self.fatigue_per_exposure * min(hist.total_exposures_7d, self.fatigue_cap)
        return {
            "affinity_offer": self.w_offer * a_offer,
            "affinity_tags": self.w_tag * a_tag,
            "fatigue": fatigue,
        }

    def delta(self, hist: ShopperHistory, offer: Offer) -> float:
        return sum(self.parts(hist, offer).values())

    @staticmethod
    def update_deltas(offer: Offer, outcome: str, p_shown: float = 0.05) -> dict[str, float]:
        if outcome == "dismiss":
            o, t = DISMISS_OFFER, DISMISS_TAG
        else:
            resid = (1.0 if outcome == "accept" else 0.0) - p_shown
            o, t = K_OFFER * resid, K_TAG * resid
        d = {f"offer:{offer.id}": o}
        d.update({f"tag:{tag}": t for tag in offer.tags})
        return d


def adjust_prob(p: float, delta: float) -> float:
    p = min(max(p, 1e-9), 1 - 1e-9)
    z = math.log(p / (1 - p)) + delta
    return 1.0 / (1.0 + math.exp(-z))
