from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from tests.helpers import TS, FixedPolicy, SlowPolicy, ctx, make_engine
from tme.config import World, load_world
from tme.core.eligibility import EligibilityChain, RuleEnv, available_rules, register_rule
from tme.core.eligibility.base import OK, Verdict
from tme.core.features import FeatureSpace
from tme.core.personalization import ShopperLayer, adjust_prob
from tme.core.state import BudgetLedger, ShopperState


@pytest.fixture()
def w() -> World:
    return load_world()


def elig(engine, c):  # type: ignore[no-untyped-def]
    return {o.id: engine.chain.evaluate(c, o) for o in engine.offers.values()}


# ---------------------------------------------------------------- eligibility
def test_vertical_and_exclusions(w: World) -> None:
    e = make_engine(w)
    v = elig(e, ctx(e))  # stagepass = ticketing
    assert v["park_venue"].eligible
    assert not v["park_airport"].eligible and v["park_airport"].code == "vertical"
    e2 = make_engine(load_world())
    v2 = elig(e2, ctx(e2, retailer_id="pantrynow"))
    assert v2["delivery_trial_10"].code == "retailer_exclusion"  # competing grocery delivery
    assert v2["stream_30"].eligible


def test_frequency_cap_and_converted(w: World) -> None:
    e = make_engine(w)
    for k in range(3):
        e.state.record_exposure("shp_test", "ride_credit", TS - k * 3600)
    v = elig(e, ctx(e))
    assert v["ride_credit"].code == "frequency_cap"
    assert "3 in 7d" in v["ride_credit"].reason
    # exposures older than 7 days do not count
    e2 = make_engine(load_world())
    for k in range(3):
        e2.state.record_exposure("shp_test", "ride_credit", TS - 8 * 86400 - k)
    assert elig(e2, ctx(e2))["ride_credit"].eligible
    e2.state.record_accept("shp_test", "ride_credit", ("mobility",), TS - 100)
    assert elig(e2, ctx(e2))["ride_credit"].code == "already_converted"


def test_budget_and_pacing(w: World) -> None:
    e = make_engine(w)
    adv = w.offers["park_venue"].advertiser
    budget = w.advertisers[adv].daily_budget
    # exhaust budget: remaining < payout
    e.ledger.book(adv, "2023-11-14", budget - 5.0)
    assert elig(e, ctx(e))["park_venue"].code == "budget"
    # other day is unaffected
    assert elig(e, ctx(e, day="2023-11-15"))["park_venue"].eligible
    # pacing: at hour 0 only ~6% of budget may be spent
    e2 = make_engine(load_world())
    e2.ledger.book(adv, "2023-11-14", budget * 0.10)
    assert elig(e2, ctx(e2, local_hour=0))["park_venue"].code == "pacing"
    assert elig(e2, ctx(e2, local_hour=20))["park_venue"].eligible


def test_rule_chain_is_pluggable(w: World) -> None:
    @register_rule("no_charity_on_mobile")
    class NoCharityMobile:
        name = "no_charity_on_mobile"

        def check(self, c, o, env):  # type: ignore[no-untyped-def]
            if o.category == "charity" and c.device == "mobile":
                return Verdict(False, "custom", "custom rule")
            return OK

    assert "no_charity_on_mobile" in available_rules()
    e = make_engine(w)
    chain = EligibilityChain.from_names(
        [*w.eligibility_rules, "no_charity_on_mobile"], RuleEnv(w, BudgetLedger())
    )
    c = ctx(e)
    assert chain.evaluate(c, w.offers["charity_roundup"]).code == "custom"
    with pytest.raises(ValueError):
        EligibilityChain.from_names(["nope"], RuleEnv(w, BudgetLedger()))


# ---------------------------------------------------------------- features
def test_feature_space_dimensions_and_cold_start_slot(w: World) -> None:
    fs = FeatureSpace(w)
    e = make_engine(w)
    c = ctx(e)
    x = fs.encode(c, w.offers["park_venue"])
    assert x.shape == (fs.dim,) and x[fs.index["bias"]] == 1.0
    assert x[fs.index["v=ticketing|oc=parking"]] == 1.0
    assert x[fs.index["dev=mobile|oc=parking"]] == 1.0
    new = dataclasses.replace(w.offers["park_venue"], id="park_new")
    fs.register_offer("park_new")
    xn = fs.encode(c, new)
    assert xn[fs.index["oid=_new0"]] == 1.0
    # a brand-new offer inherits category/tag features => a cold-start prior without id weight
    assert xn[fs.index["v=ticketing|oc=parking"]] == 1.0


# ---------------------------------------------------------------- scoring / selection
def test_ev_selection_and_floor(w: World) -> None:
    table = {"park_venue": 0.10, "ride_credit": 0.30, "stream_30": 0.02}
    e = make_engine(w, {"fixed": FixedPolicy(table)})
    d = e.decide(ctx(e), "fixed")
    # EV: park 0.10*12=1.2, ride 0.30*10=3.0, stream 0.02*25=0.5 -> ride wins (EV, not P)
    assert d.offer is not None and d.offer.id == "ride_credit"
    assert d.expected_value == pytest.approx(3.0)
    ranks = {c.offer_id: c.rank for c in d.candidates if c.eligible}
    assert ranks["ride_credit"] == 1 and ranks["park_venue"] == 2


def test_show_nothing_when_nothing_clears_floor(w: World) -> None:
    e = make_engine(w, {"fixed": FixedPolicy({o: 0.001 for o in w.offers})})
    d = e.decide(ctx(e), "fixed")
    assert d.offer is None and d.expected_value == 0.0 and d.propensity == 1.0
    assert any(c.eligible and not c.passes_floor for c in d.candidates)
    assert not e.pending  # nothing shown, nothing to learn from


def test_floor_beats_ev(w: World) -> None:
    # highest EV arm is below the floor (p=0.005 * $40) -> must not be chosen
    table = {o: 0.05 for o in w.offers}
    table["travel_ins_premium"] = 0.005
    e = make_engine(w, {"fixed": FixedPolicy(table)})
    d = e.decide(ctx(e, retailer_id="farway"), "fixed")
    assert d.offer is not None and d.offer.id != "travel_ins_premium"


def test_propensity_random_and_decision_logged(w: World) -> None:
    e = make_engine(w)
    d = e.decide(ctx(e), "random")
    assert d.propensity == pytest.approx(1 / d.n_eligible)
    row = e.sink.decisions[-1]  # type: ignore[attr-defined]
    assert row["propensity"] == d.propensity and row["policy"] == "random"
    assert row["candidates"] and row["decision_id"] == d.decision_id


def test_timeout_fallback(w: World) -> None:
    e = make_engine(w, {"slow": SlowPolicy({})})
    d = e.decide(ctx(e), "slow", timeout_ms=40)
    assert d.fallback_used is True
    assert d.offer is not None  # still serves something sensible
    assert d.latency_ms < 150
    d2 = e.decide(ctx(e, shopper_id="shp_b"), "fixed" if "fixed" in e.policies else "random")
    assert d2.fallback_used is False


def test_failing_policy_falls_back(w: World) -> None:
    class Boom(FixedPolicy):
        def score(self, X, offers, rng):  # type: ignore[no-untyped-def]
            raise RuntimeError("boom")

    e = make_engine(w, {"boom": Boom({})})
    d = e.decide(ctx(e), "boom", timeout_ms=40)
    assert d.fallback_used and d.offer is not None


# ---------------------------------------------------------------- per-shopper layer
def test_affinity_and_fatigue(w: World) -> None:
    layer = ShopperLayer()
    st = ShopperState()
    offer = w.offers["park_venue"]
    st.add_affinity("s", ShopperLayer.update_deltas(offer, "accept", 0.1))
    h = st.history("s", TS, "ticketing")
    assert h.affinity["offer:park_venue"] == pytest.approx(0.81)  # 0.9 * (1 - 0.1)
    assert h.affinity["tag:parking"] == pytest.approx(0.45)
    assert layer.delta(h, offer) > 0
    st.add_affinity("s", ShopperLayer.update_deltas(offer, "dismiss"))
    st.add_affinity("s", ShopperLayer.update_deltas(offer, "dismiss"))
    assert layer.delta(st.history("s", TS, "ticketing"), offer) < 0
    # ignoring an offer the shopper was unlikely to take barely moves affinity
    ig = ShopperLayer.update_deltas(offer, "ignore", 0.03)
    assert -0.05 < ig["offer:park_venue"] < 0
    for _ in range(4):
        st.record_exposure("s", "ride_credit", TS - 10)
    h2 = st.history("s", TS, "ticketing")
    assert layer.parts(h2, offer)["fatigue"] < 0
    assert adjust_prob(0.1, 1.0) > 0.1 > adjust_prob(0.1, -1.0)


def test_feedback_updates_shopper_and_diff(w: World) -> None:
    e = make_engine(w, {"fixed": FixedPolicy({"park_venue": 0.2})})
    c = ctx(e)
    d = e.decide(c, "fixed")
    assert d.offer is not None and d.offer.id == "park_venue"
    diff = e.feedback(d.decision_id, "accept")
    assert diff is not None
    assert diff["shopper"]["after"] > diff["shopper"]["before"]
    assert diff["shopper"]["capped"] is True  # already converted
    c2 = ctx(e)
    assert "park_venue" in c2.history.converted
    assert e.ledger.spent(d.offer.advertiser, "2023-11-14") == d.offer.payout
    row = e.sink.feedback[-1]  # type: ignore[attr-defined]
    assert row["outcome"] == "accept" and row["reward"] == d.offer.payout
    # the shopper layer lifts a related offer's p for this shopper
    d2 = e.decide(c2, "fixed")
    cand = {x.offer_id: x for x in d2.candidates if x.eligible}
    assert "park_venue" not in cand
    with pytest.raises(ValueError):
        e.feedback("x", "bogus")


def test_layer_flag_disables_adjustment(w: World) -> None:
    w2 = load_world()
    w2.flags.per_shopper_layer = False
    e = make_engine(w2, {"fixed": FixedPolicy({"ride_credit": 0.2})})
    e.state.add_affinity("shp_test", {"offer:ride_credit": 1.5})
    d = e.decide(ctx(e), "fixed")
    c = next(x for x in d.candidates if x.offer_id == "ride_credit")
    assert c.p == pytest.approx(0.2, abs=1e-4)
    w3 = load_world()
    e3 = make_engine(w3, {"fixed": FixedPolicy({"ride_credit": 0.2})})
    e3.state.add_affinity("shp_test", {"offer:ride_credit": 1.5})
    c3 = next(x for x in e3.decide(ctx(e3), "fixed").candidates if x.offer_id == "ride_credit")
    assert c3.p > 0.2


def test_state_reset() -> None:
    st = ShopperState()
    st.record_order("a", "food")
    st.record_exposure("a", "x", TS)
    st.reset("a")
    h = st.history("a", TS, "food")
    assert h.n_orders == 0 and not h.exposures_7d


def test_seeded_decisions_reproducible(w: World) -> None:
    a = make_engine(w, seed=5).decide(ctx(make_engine(w)), "random", rng=np.random.default_rng(9))
    e = make_engine(load_world())
    b = e.decide(ctx(e), "random", rng=np.random.default_rng(9))
    assert a.offer is not None and b.offer is not None and a.offer.id == b.offer.id
