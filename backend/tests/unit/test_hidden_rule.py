from __future__ import annotations

import numpy as np

from tme.config import World
from tme_sim.hidden_rule import HiddenRule, Situation


def sit(**kw: object) -> Situation:
    base: dict[str, object] = dict(
        shopper_id="shp_t",
        vertical="ticketing",
        local_hour=20,
        weekday=4,
        device="mobile",
        segment="returning",
        persona=None,
        basket_value=95.0,
    )
    base.update(kw)
    return Situation(**base)  # type: ignore[arg-type]


def test_headline_interaction(world: World) -> None:
    rule = HiddenRule("rule_v1")
    park = world.offers["park_venue"]
    good = rule.p_true(sit(), park)
    bad = rule.p_true(sit(local_hour=10, device="desktop"), park)
    assert good > 2.5 * bad


def test_drift_changes_parking(world: World) -> None:
    v1, v2 = HiddenRule("rule_v1"), HiddenRule("rule_v2")
    park = world.offers["park_venue"]
    assert v2.p_true(sit(), park) < 0.5 * v1.p_true(sit(), park)
    free = world.offers["delivery_free_week"]
    s = sit(vertical="food", basket_value=68.0)
    assert v2.p_true(s, free) > 1.5 * v1.p_true(s, free)


def test_converted_and_fatigue(world: World) -> None:
    rule = HiddenRule("rule_v1")
    o = world.offers["ride_credit"]
    assert rule.p_true(sit(already_converted=True), o) < 0.05 * rule.p_true(sit(), o)
    assert rule.p_true(sit(exposures_7d=3), o) < rule.p_true(sit(exposures_7d=0), o)


def test_premium_depends_on_basket(world: World) -> None:
    rule = HiddenRule("rule_v1")
    o = world.offers["travel_ins_premium"]
    hi = rule.p_true(sit(vertical="travel", basket_value=900.0), o)
    lo = rule.p_true(sit(vertical="travel", basket_value=150.0), o)
    assert hi > 3 * lo


def test_sampling_is_seeded(world: World) -> None:
    rule = HiddenRule()
    o = world.offers["stream_30"]
    a = [rule.sample(sit(), o, np.random.default_rng(3)) for _ in range(5)]
    b = [rule.sample(sit(), o, np.random.default_rng(3)) for _ in range(5)]
    assert a == b
    assert set(a) <= {"accept", "ignore", "dismiss"}
