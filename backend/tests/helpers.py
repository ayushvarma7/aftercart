from __future__ import annotations

import time
from typing import Any

import numpy as np

from tme.config import Offer, World
from tme.core.context import DecisionContext
from tme.core.engine import Engine
from tme.core.features import FeatureSpace
from tme.core.sink import MemorySink
from tme.policies.base import Policy, Scores, Vec
from tme.policies.popularity import PopularityPolicy
from tme.policies.random_policy import RandomPolicy

TS = 1_700_000_000.0  # fixed instant for tests


class FixedPolicy(Policy):
    """Scores each offer by a fixed table (offer_id -> p). Learns nothing."""

    name = "fixed"

    def __init__(self, table: dict[str, float], std: float = 0.0) -> None:
        super().__init__()
        self.table = table
        self.std = std

    def score(self, X: Vec, offers: list[Offer], rng: np.random.Generator) -> Scores:
        p = np.array([self.table.get(o.id, 0.05) for o in offers])
        return Scores(p=p, std=np.full(len(offers), self.std), p_decision=p)


class SlowPolicy(FixedPolicy):
    name = "slow"

    def score(self, X: Vec, offers: list[Offer], rng: np.random.Generator) -> Scores:
        time.sleep(0.3)
        return super().score(X, offers, rng)


def make_engine(world: World, extra: dict[str, Policy] | None = None, seed: int = 0) -> Engine:
    fs = FeatureSpace(world)
    pols: dict[str, Policy] = {"random": RandomPolicy(), "popularity": PopularityPolicy()}
    pols.update(extra or {})
    return Engine(world, pols, features=fs, sink=MemorySink(), seed=seed)


def ctx(engine: Engine, **kw: Any) -> DecisionContext:
    base: dict[str, Any] = dict(
        shopper_id="shp_test",
        retailer_id="stagepass",
        basket_value=95.0,
        n_items=2,
        categories=("concert",),
        device="mobile",
        local_hour=20,
        weekday=4,
        ts=TS,
        day="2023-11-14",
        segment="returning",
        persona=None,
    )
    base.update(kw)
    return engine.build_context(**base)
