from __future__ import annotations

import dataclasses
import json

import numpy as np
import pytest

from tests.helpers import ctx, make_engine
from tme.config import World, load_world
from tme.core.features import FeatureSpace
from tme.policies.base import Scores
from tme.policies.epsilon_greedy import EpsilonGreedyPolicy
from tme.policies.lin_ts import LinTSPolicy
from tme.policies.popularity import PopularityPolicy
from tme.policies.registry import build_policies
from tme.storage.modelstore import decode_state, encode_state


@pytest.fixture()
def fs(world: World) -> FeatureSpace:
    return FeatureSpace(world)


def vec(fs: FeatureSpace, world: World, offer_id: str = "park_venue") -> np.ndarray:
    e = make_engine(world)
    return fs.encode(ctx(e), world.offers[offer_id])


def test_registry_builds_every_configured_policy(world: World, fs: FeatureSpace) -> None:
    pols = build_policies(world, fs.dim)
    assert {"random", "popularity", "logistic", "eps_greedy", "lin_ts", "lin_ts_cold"} <= set(pols)
    assert pols["lin_ts_discounted"].discount == 0.999  # type: ignore[attr-defined]


def test_popularity_learns_global_rate(world: World) -> None:
    p = PopularityPolicy(prior_n=10, prior_rate=0.05)
    o = world.offers["stream_30"]
    base = p.rate(o.id)
    for _ in range(40):
        p.update(np.zeros(3), o, True)
    assert p.rate(o.id) > base
    st = PopularityPolicy(prior_n=10, prior_rate=0.05)
    st.load_state_dict(p.state_dict())
    assert st.rate(o.id) == p.rate(o.id)


def test_epsilon_decays_and_floors(fs: FeatureSpace, world: World) -> None:
    pol = EpsilonGreedyPolicy(fs.dim, eps0=0.2, decay=0.01, eps_min=0.03)
    e0 = pol.epsilon()
    x = vec(fs, world)
    for _ in range(300):
        pol.update(x, world.offers["park_venue"], False)
    assert pol.epsilon() < e0
    for _ in range(5000):
        pol.n_updates += 1
    assert pol.epsilon() == pytest.approx(0.03)


def test_epsilon_propensities_sum_to_one(fs: FeatureSpace, world: World) -> None:
    pol = EpsilonGreedyPolicy(fs.dim, eps0=0.3)
    offers = [
        world.offers[k] for k in ("park_venue", "ride_credit", "stream_30", "charity_roundup")
    ]
    ev = np.array([5.0, 2.0, 1.0, 0.5])
    mask = np.ones(4, dtype=bool)
    sc = Scores(p=ev, std=np.zeros(4), p_decision=ev)
    rng = np.random.default_rng(0)
    seen: dict[int, float] = {}
    for _ in range(400):
        c = pol.choose(sc, ev, mask, offers, rng)
        assert c.index is not None
        seen[c.index] = c.propensity
    assert sum(seen.values()) == pytest.approx(1.0)
    assert seen[0] == pytest.approx(0.7 + 0.3 / 4)


def test_epsilon_learns_from_feedback(fs: FeatureSpace, world: World) -> None:
    pol = EpsilonGreedyPolicy(fs.dim)
    x = vec(fs, world)
    p0 = pol.score(x[None, :], [world.offers["park_venue"]], np.random.default_rng(0)).p[0]
    for _ in range(20):
        pol.update(x, world.offers["park_venue"], True)
    p1 = pol.score(x[None, :], [world.offers["park_venue"]], np.random.default_rng(0)).p[0]
    assert p1 > p0


def test_lints_update_raises_mean_and_shrinks_uncertainty(fs: FeatureSpace, world: World) -> None:
    pol = LinTSPolicy(fs.dim, v=0.5, l2=1.0)
    o = world.offers["park_venue"]
    x = vec(fs, world)
    s0 = pol.score(x[None, :], [o], np.random.default_rng(0))
    for _ in range(60):
        pol.update(x, o, True)
    s1 = pol.score(x[None, :], [o], np.random.default_rng(0))
    assert s1.p[0] > s0.p[0] and s1.std[0] < s0.std[0]
    assert s1.p_samples is not None and s1.p_samples.shape == (32, 1)
    assert s1.p_decision[0] == s1.p_samples[0, 0]
    assert pol.version().startswith("lin_ts@") and pol.version().endswith("#60")


def test_lints_samples_vary_and_are_seeded(fs: FeatureSpace, world: World) -> None:
    pol = LinTSPolicy(fs.dim, v=0.5)
    X = np.vstack([vec(fs, world, "park_venue"), vec(fs, world, "ride_credit")])
    offers = [world.offers["park_venue"], world.offers["ride_credit"]]
    a = pol.score(X, offers, np.random.default_rng(1)).p_decision
    b = pol.score(X, offers, np.random.default_rng(1)).p_decision
    c = pol.score(X, offers, np.random.default_rng(2)).p_decision
    assert np.allclose(a, b) and not np.allclose(a, c)


def test_discount_keeps_uncertainty_higher(fs: FeatureSpace, world: World) -> None:
    o = world.offers["park_venue"]
    x = vec(fs, world)
    plain, disc = LinTSPolicy(fs.dim, discount=1.0), LinTSPolicy(fs.dim, discount=0.97)
    for _ in range(200):
        plain.update(x, o, False)
        disc.update(x, o, False)
    sp = plain.score(x[None, :], [o], np.random.default_rng(0)).std[0]
    sd = disc.score(x[None, :], [o], np.random.default_rng(0)).std[0]
    assert sd > sp


def test_discounted_adapts_faster_to_drift(fs: FeatureSpace, world: World) -> None:
    o = world.offers["park_venue"]
    x = vec(fs, world)
    plain, disc = LinTSPolicy(fs.dim, discount=1.0), LinTSPolicy(fs.dim, discount=0.97)
    rng = np.random.default_rng(0)
    for pol in (plain, disc):
        for _ in range(300):
            pol.update(x, o, bool(rng.random() < 0.5))  # popular
        for _ in range(60):
            pol.update(x, o, False)  # demand collapses
    pp = plain.score(x[None, :], [o], rng).p[0]
    pd_ = disc.score(x[None, :], [o], rng).p[0]
    assert pd_ < pp


def test_cold_start_prior_is_uncertain(world: World) -> None:
    fs = FeatureSpace(world)
    pol = LinTSPolicy(fs.dim, v=0.5, l2=1.0)
    e = make_engine(world)
    c = ctx(e)
    old = world.offers["stream_30"]
    new = dataclasses.replace(old, id="new_x")
    fs.register_offer("new_x")
    X = np.vstack([fs.encode(c, old), fs.encode(c, new)])
    for _ in range(80):
        pol.update(X[0], old, False)
    sc = pol.score(X, [old, new], np.random.default_rng(0))
    assert sc.std[1] > sc.std[0]  # unseen offer slot => wider posterior => explored more
    assert abs(sc.p[1] - sc.p[0]) < 0.05  # but category/tag features give a sane prior mean


def test_state_roundtrip_through_npz(fs: FeatureSpace, world: World) -> None:
    pol = LinTSPolicy(fs.dim)
    o, x = world.offers["park_venue"], vec(fs, world)
    for k in range(25):
        pol.update(x, o, k % 4 == 0)
    blob = encode_state(pol.state_dict())
    clone = LinTSPolicy(fs.dim)
    clone.load_state_dict(decode_state(blob))
    a = pol.score(x[None, :], [o], np.random.default_rng(3))
    b = clone.score(x[None, :], [o], np.random.default_rng(3))
    assert clone.n_updates == 25 and a.p[0] == pytest.approx(b.p[0], rel=1e-6)


def test_logged_propensities_are_valid_for_ope(world: World) -> None:
    """IPS identity: E[1/pi(A)] equals the number of arms in the support."""
    fs = FeatureSpace(world)
    pols = build_policies(world, fs.dim)
    from tme.core.engine import Engine
    from tme.core.sink import MemorySink

    for name in ("eps_greedy", "lin_ts_cold"):
        eng = Engine(world, pols, features=fs, sink=MemorySink(), seed=3, propensity_samples=64)
        inv, support = [], set()
        for i in range(500):
            c = ctx(eng, shopper_id=f"s{i}", retailer_id="stagepass")
            d = eng.decide(c, name, explain=False)
            assert d.offer is not None and 0 < d.propensity <= 1
            eng.ledger.settle(d.decision_id, False)  # release the budget hold, learn nothing
            inv.append(1 / d.propensity)
            support = {x.offer_id for x in d.candidates if x.eligible}
        assert np.mean(inv) == pytest.approx(len(support), rel=0.3)


def test_json_config_policy_params_override() -> None:
    w = load_world()
    w.policies["lin_ts"].params["v"] = 0.9
    pol = build_policies(w, 50)["lin_ts"]
    assert pol.v == 0.9  # type: ignore[attr-defined]
    assert json.dumps(w.flags.as_dict())
