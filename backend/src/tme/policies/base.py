"""Policy interface. A policy scores candidate offers and learns from feedback."""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from tme.config import Offer

Vec = NDArray[np.float64]
Mask = NDArray[np.bool_]


@dataclass
class Scores:
    p: Vec  # posterior-mean / point estimate of P(accept)
    std: Vec  # uncertainty (0 where not available)
    p_decision: Vec  # value used to rank (sampled for Thompson sampling)
    p_samples: Vec | None = None  # (M, n) extra posterior samples; row 0 == p_decision


@dataclass
class Choice:
    index: int | None
    propensity: float
    explore: bool = False


class Policy(ABC):
    name: str = "policy"
    learns: bool = False
    uses_shopper_layer: bool = True

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.n_updates = 0

    def version(self) -> str:
        return f"{self.name}#{self.n_updates}"

    @abstractmethod
    def score(self, X: Vec, offers: list[Offer], rng: np.random.Generator) -> Scores: ...

    def choose(
        self,
        scores: Scores,
        ev_decision: Vec,
        mask: Mask,
        offers: list[Offer],
        rng: np.random.Generator,
    ) -> Choice:
        """Default: argmax expected value among floor-passing arms, deterministic."""
        if not mask.any():
            return Choice(None, 1.0)
        masked = np.where(mask, ev_decision, -np.inf)
        return Choice(int(np.argmax(masked)), 1.0, False)

    def update(self, x: Vec, offer: Offer, accepted: bool) -> None:  # noqa: B027
        """Learn from one outcome. Non-learning policies ignore it."""

    def contributions(self, x: Vec) -> Vec | None:
        """Per-feature logit contributions for explanations (linear policies only)."""
        return None

    def state_dict(self) -> dict[str, Any]:
        return {"n_updates": self.n_updates}

    def load_state_dict(self, state: dict[str, Any]) -> None:
        self.n_updates = int(state.get("n_updates", 0))
