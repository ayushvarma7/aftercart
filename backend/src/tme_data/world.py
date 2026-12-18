"""Constants that define the fictional world's synthetic attributes (documented in DATA_CARD)."""

from __future__ import annotations

import math

import numpy as np

VERTICALS = ["ticketing", "apparel", "travel", "electronics", "food"]
RETAILER_OF = {
    "ticketing": "stagepass",
    "apparel": "threadline",
    "travel": "farway",
    "electronics": "voltcart",
    "food": "pantrynow",
}
PRODUCT_PREFIX = {
    "stagepass": "sp",
    "threadline": "tl",
    "farway": "fw",
    "voltcart": "vc",
    "pantrynow": "pn",
}

# (median basket in fictional dollars, log-sigma) per vertical; the real basket QUANTILE is
# preserved and mapped through these lognormals.
PRICE_PROFILE = {
    "ticketing": (95.0, 0.55),
    "apparel": (75.0, 0.55),
    "travel": (420.0, 0.65),
    "electronics": (260.0, 0.75),
    "food": (68.0, 0.45),
}

# Mixture-of-gaussians hour-of-day profiles: (mean_hour, sd, weight). UCI timestamps are UK
# business hours so hour of day is resampled from these (documented bias).
HOUR_PROFILE = {
    "ticketing": [(13.0, 3.0, 0.25), (20.5, 2.0, 0.75)],
    "apparel": [(13.0, 2.0, 0.40), (20.0, 2.5, 0.60)],
    "travel": [(10.0, 2.5, 0.35), (21.0, 2.5, 0.65)],
    "electronics": [(12.5, 3.0, 0.30), (21.5, 2.5, 0.70)],
    "food": [(8.5, 1.5, 0.35), (17.5, 2.0, 0.50), (22.0, 2.0, 0.15)],
}

CATEGORIES = {
    "stagepass": ["concert", "sports", "theatre", "comedy", "festival"],
    "threadline": ["sneakers", "jackets", "denim", "accessories", "basics"],
    "farway": ["flight", "hotel", "car_hire", "package", "rail"],
    "voltcart": ["laptop", "headphones", "phone", "monitor", "gadget"],
    "pantrynow": ["weekly_basket", "snacks", "fresh", "drinks", "household"],
}

NAME_PARTS = {
    "stagepass": (
        [
            "Arena Night",
            "Rooftop Sessions",
            "Harbor Lights",
            "Neon Echo",
            "Velvet Hour",
            "Last Row",
        ],
        ["Tour", "Live", "Showcase", "Final", "Matinee", "Gala"],
    ),
    "threadline": (
        ["Atlas", "Marlow", "Juniper", "Kestrel", "Hollis", "Tern"],
        ["Runner", "Bomber", "Selvedge", "Tote", "Crew", "Parka"],
    ),
    "farway": (
        ["Lisbon", "Osaka", "Reykjavik", "Marrakesh", "Lima", "Tallinn"],
        ["Return Flight", "3-Night Stay", "Rail Pass", "Weekender", "Car Hire", "City Package"],
    ),
    "voltcart": (
        ["Arc", "Nimbus", "Pulse", "Vector", "Helix", "Orbit"],
        ["Laptop 14", "Headphones", "Phone S", "Monitor 27", "Dock Pro", "Speaker Mini"],
    ),
    "pantrynow": (
        ["Weekly", "Breakfast", "Snack", "Fresh", "Cupboard", "Brew"],
        ["Basket", "Box", "Bundle", "Stock-up", "Pack", "Crate"],
    ),
}

DEVICE_MIX = {"mobile": 0.58, "desktop": 0.34, "tablet": 0.08}
PERSONAS = ["student", "family", "business_traveler", "concertgoer", "bargain_hunter"]
ID_SALT = "tme-v1"  # fixed public salt: IDs are synthetic hashes of the source customer id


def hour_bucket(h: int) -> str:
    if 5 <= h < 12:
        return "morning"
    if 12 <= h < 17:
        return "afternoon"
    if 17 <= h < 23:
        return "evening"
    return "night"


def sample_hours(rng: np.random.Generator, vertical: str, n: int) -> np.ndarray:
    comps = HOUR_PROFILE[vertical]
    w = np.array([c[2] for c in comps])
    idx = rng.choice(len(comps), size=n, p=w / w.sum())
    mu = np.array([c[0] for c in comps])[idx]
    sd = np.array([c[1] for c in comps])[idx]
    return np.mod(np.rint(rng.normal(mu, sd)), 24).astype(int)


def norm_ppf(q: np.ndarray) -> np.ndarray:
    from scipy.stats import norm

    return np.asarray(norm.ppf(np.clip(q, 1e-4, 1 - 1e-4)))


def map_basket(quantile: np.ndarray, vertical: str) -> np.ndarray:
    med, sigma = PRICE_PROFILE[vertical]
    return np.asarray(np.round(med * np.exp(sigma * norm_ppf(quantile)), 2))


def price_floor(vertical: str) -> float:
    med, sigma = PRICE_PROFILE[vertical]
    return round(med * math.exp(-2.5 * sigma), 2)
