"""HIDDEN ground-truth acceptance model for SIMULATED shoppers only.

The service package ``tme`` must never import this module (enforced by import-linter and
``tests/test_import_boundary.py``). Real website clicks are real feedback and never touch it.

logit = base(category) + sum(interactions) + shopper effect + shopper x category taste
        - 0.5 * exposures_7d(offer) - 4 * already_converted + related-offer lift + noise

``rule_v2`` models drift: parking demand collapses, a delivery free-week becomes hot in the
evening, and the premium effect is halved.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass

import numpy as np

from tme.config import Offer

RULE_VERSIONS = ("rule_v1", "rule_v2")
CONTEXT_GAIN = 1.4  # strength of context interactions relative to base rates (world design knob)

DEFAULT_BASE_LOGIT = -3.5  # campaigns launched from the studio may use a new category
BASE_LOGIT = {
    "parking": -3.4,
    "rideshare": -3.2,
    "food_delivery": -3.3,
    "streaming": -3.4,
    "insurance": -3.6,
    "warranty": -3.5,
    "fitness": -3.7,
    "charity": -2.3,
    "connectivity": -3.6,
    "care": -3.6,
    "accessory": -3.5,
    "lounge": -3.7,
    "snack": -3.4,
}

# Where in the checkout the offer appears shifts willingness (logit). Confirmation is the
# reference; the payment page is a harder sell, order status is a cold re-visit.
PLACEMENT_SHIFT = {"cart": 0.0, "payment": -0.2, "confirmation": 0.0, "order_status": -0.6}
PERK_LIFT_PER_DOLLAR = 0.3  # a perk's discount makes it more attractive (logit per $)
ADDON_PRICE_DRAG = 0.8  # an add-on costing a large share of the basket sells worse
# How an offer is presented matters, differently by device. The service must discover this.
CREATIVE_LIFT = {
    ("urgency", "mobile"): 0.30,
    ("urgency", "desktop"): -0.05,
    ("social", "desktop"): 0.25,
    ("social", "mobile"): 0.0,
}
LAYOUT_LIFT = {
    ("compact", "mobile"): 0.20,
    ("compact", "desktop"): -0.10,
    ("banner", "desktop"): 0.15,
    ("banner", "mobile"): -0.20,
}
ABANDON_BASE = {"cart": 0.001, "payment": 0.003}
ABANDON_IRRELEVANT = {"cart": 0.007, "payment": 0.02}  # extra, when the offer is a poor fit
VERTICAL_MEDIAN = {
    "ticketing": 95.0,
    "apparel": 75.0,
    "travel": 420.0,
    "electronics": 260.0,
    "food": 68.0,
}


@dataclass(frozen=True)
class Situation:
    """Everything the hidden rule may look at. Built by the simulator, not the service."""

    shopper_id: str
    vertical: str
    local_hour: int
    weekday: int
    device: str
    segment: str
    persona: str | None
    basket_value: float
    exposures_7d: int = 0  # of the candidate offer
    already_converted: bool = False  # candidate offer accepted before
    sibling_converted: bool = False  # accepted an offer sharing a tag
    placement: str = "confirmation"
    creative: str = "plain"
    layout: str = "card"


def _hash_normal(key: str) -> float:
    h = hashlib.sha256(key.encode()).digest()
    u = (int.from_bytes(h[:8], "big") + 0.5) / 2**64
    # inverse normal via numpy-free rational approximation (Acklam-lite through erfinv series)
    from statistics import NormalDist

    return NormalDist().inv_cdf(min(max(u, 1e-9), 1 - 1e-9))


class HiddenRule:
    def __init__(
        self, version: str = "rule_v1", noise_sd: float = 0.3, taste_sd: float = 0.5
    ) -> None:
        if version not in RULE_VERSIONS:
            raise ValueError(f"unknown rule version {version}")
        self.version = version
        self.noise_sd = noise_sd
        self.taste_sd = taste_sd  # persistence of shopper x category taste
        self._effects: dict[str, float] = {}
        self.offer_lift: dict[str, float] = {}  # runtime-launched offers: true appeal (logit)

    def set_version(self, version: str) -> None:
        if version not in RULE_VERSIONS:
            raise ValueError(f"unknown rule version {version}")
        self.version = version

    def _effect(self, key: str, sd: float) -> float:
        v = self._effects.get(key)
        if v is None:
            v = sd * _hash_normal(key)
            self._effects[key] = v
        return v

    def logit(self, s: Situation, o: Offer) -> float:
        v2 = self.version == "rule_v2"
        h = s.local_hour
        evening = 17 <= h < 23
        night = h >= 22 or h < 5
        weekend = s.weekday >= 5
        ratio = s.basket_value / VERTICAL_MEDIAN[s.vertical]
        tags = set(o.tags)
        z = (
            BASE_LOGIT.get(o.category, DEFAULT_BASE_LOGIT) - 1.4
        )  # global shift: crowd average of a few percent

        zi = 0.0
        # ticketing + evening + mobile -> parking (the headline interaction)
        if o.category == "parking":
            if s.vertical == "ticketing":
                zi += 0.6 + (1.3 if evening else 0.0) + (0.9 if s.device == "mobile" else 0.0)
            if s.vertical == "travel":
                zi += 0.5 + (0.4 if s.persona == "business_traveler" else 0.0)
            if v2:
                zi -= 1.5
        if o.category == "rideshare":
            if s.vertical == "ticketing" and evening:
                zi += 1.0
            if night:
                zi += 0.5
            if o.id == "airport_transfer" and s.persona == "business_traveler":
                zi += 0.9
        # premium: high basket up, low basket down; v2 halves the effect
        if o.premium:
            eff = 1.3 if ratio > 1.3 else (-0.9 if ratio < 0.7 else 0.0)
            zi += eff * (0.5 if v2 else 1.0)
        # travel + weekend -> insurance
        if o.category == "insurance" and s.vertical == "travel":
            zi += 0.4 + (1.4 if weekend else 0.0)
        # new shoppers like trials; returning less so
        if "trial" in tags:
            zi += 0.9 if s.segment == "new" else -0.2
            if s.persona in ("student", "bargain_hunter"):
                zi += 0.5
        if o.category == "care" and s.vertical == "apparel":
            zi += 1.2
        if o.category == "warranty" and s.vertical == "electronics":
            zi += 1.0 + (0.5 if ratio > 1.0 else 0.0)
        if o.category == "food_delivery":
            if night:
                zi += 0.8
            if s.persona == "family":
                zi += 0.5
            if v2 and o.id == "delivery_free_week" and evening:
                zi += 1.2
        if "subscription" in tags and s.device == "desktop":
            zi += 0.4
        if o.category == "charity":
            zi += 0.3 if s.device == "mobile" else 0.0
            if s.persona == "bargain_hunter":
                zi -= 0.5
        if o.category == "fitness" and s.vertical == "apparel":
            zi += 0.7
        if o.category == "connectivity" and s.vertical == "travel":
            zi += 0.9
        if o.category == "streaming" and s.persona == "concertgoer":
            zi += 0.4
        if o.category == "parking" and s.persona == "concertgoer":
            zi += 0.4

        if o.category == "accessory" and s.vertical == "electronics":
            zi += 0.8
        if o.category == "lounge" and s.vertical == "travel":
            zi += 1.0 + (0.6 if s.persona == "business_traveler" else 0.0)
        if o.category == "snack" and s.vertical in ("ticketing", "food"):
            zi += 0.7

        z += CONTEXT_GAIN * zi
        z += PLACEMENT_SHIFT.get(s.placement, 0.0)
        z += CREATIVE_LIFT.get((s.creative, s.device), 0.0) + LAYOUT_LIFT.get(
            (s.layout, s.device), 0.0
        )
        if o.kind == "perk":
            z += PERK_LIFT_PER_DOLLAR * o.discount
        elif o.kind == "addon":
            z -= ADDON_PRICE_DRAG * min(1.0, o.price / max(s.basket_value, 1.0))

        z += self.offer_lift.get(o.id, 0.0)
        # per-shopper random effects
        z += self._effect(f"g:{s.shopper_id}", 0.35)
        z += self._effect(f"c:{s.shopper_id}:{o.category}", self.taste_sd)
        # state terms
        z -= 0.5 * s.exposures_7d
        if s.already_converted:
            z -= 4.0
        elif s.sibling_converted:
            z += 0.5
        return z

    def p_true(self, s: Situation, o: Offer) -> float:
        """Noise-free acceptance probability (used for oracle baselines and regret)."""
        return 1.0 / (1.0 + math.exp(-self.logit(s, o)))

    def sample(self, s: Situation, o: Offer, rng: np.random.Generator) -> str:
        return self.outcome(s, o, float(rng.normal()), float(rng.random()), float(rng.random()))

    def outcome(
        self, s: Situation, o: Offer, noise: float, u_accept: float, u_dismiss: float
    ) -> str:
        """Outcome from pre-drawn randomness (common random numbers across compared policies)."""
        z = self.logit(s, o) + self.noise_sd * noise
        p = 1.0 / (1.0 + math.exp(-z))
        if u_accept < p:
            return "accept"
        p_dismiss = 0.05 + 0.25 * (1.0 - min(1.0, p / 0.15))
        return "dismiss" if u_dismiss < p_dismiss else "ignore"

    def abandon_prob(self, s: Situation, p_accept: float | None) -> float:
        """Chance the shopper leaves the checkout because of what was shown on the way to paying.

        ``p_accept`` is the noise-free acceptance probability of the shown offer; a poor fit is a
        distraction and drives most of the abandonment. Nothing shown, nothing to abandon over.
        """
        if p_accept is None or s.placement not in ABANDON_BASE:
            return 0.0
        poor_fit = 1.0 - min(1.0, p_accept / 0.12)
        return ABANDON_BASE[s.placement] + ABANDON_IRRELEVANT[s.placement] * poor_fit
