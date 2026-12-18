"""The decision engine: eligibility -> features -> scoring -> shopper layer -> EV selection.

Pure Python + numpy; no web framework and no simulator imports.
"""

from __future__ import annotations

import dataclasses
import threading
import time
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from tme.config import Offer, World
from tme.core.breaker import CircuitBreaker
from tme.core.context import DecisionContext, ShopperHistory
from tme.core.creative import DEFAULT_ARM, CreativeBandit
from tme.core.eligibility import EligibilityChain, RuleEnv
from tme.core.explain import signals_used, top_contributions
from tme.core.features import FeatureSpace, Vec
from tme.core.guardrail import Guardrail
from tme.core.personalization import ShopperLayer, adjust_prob
from tme.core.quality import QualityTracker
from tme.core.session import SessionDecision, SessionStore
from tme.core.sink import DecisionSink, NullSink
from tme.core.state import BudgetLedger, ShopperState
from tme.policies.base import Choice, Policy, Scores
from tme.policies.registry import build_policies

OUTCOMES = ("accept", "ignore", "dismiss", "abandon")


@dataclass
class Candidate:
    offer_id: str
    eligible: bool
    code: str = ""
    reason: str = ""
    p: float = 0.0
    std: float = 0.0
    ev: float = 0.0
    passes_floor: bool = False
    rank: int | None = None
    layer_delta: float = 0.0
    p_sample: float | None = None
    quality: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        if not self.eligible:
            return {
                "offer_id": self.offer_id,
                "eligible": False,
                "filter_reason": self.reason,
                "filter_code": self.code,
            }
        return {
            "offer_id": self.offer_id,
            "eligible": True,
            "p": round(self.p, 4),
            "std": round(self.std, 4),
            "ev": round(self.ev, 4),
            "passes_floor": self.passes_floor,
            "rank": self.rank,
            "layer_delta": round(self.layer_delta, 3),
            "p_sample": None if self.p_sample is None else round(self.p_sample, 4),
            "quality": round(self.quality, 3),
        }


@dataclass
class Decision:
    decision_id: str
    order_id: str
    offer: Offer | None
    p_accept: float
    p_std: float
    expected_value: float
    propensity: float
    explore: bool
    fallback_used: bool
    policy: str
    policy_version: str
    latency_ms: float
    candidates: list[Candidate]
    contributions: list[dict[str, float | str]]
    signals: list[str]
    ctx: DecisionContext
    n_eligible: int = 0
    timings_ms: dict[str, float] = field(default_factory=dict)
    tier: str = "primary"  # which scorer answered: primary | logistic | popularity | static
    creative: str = "plain"
    layout: str = "card"


@dataclass
class Pending:
    ctx: DecisionContext
    offer: Offer
    x: Vec
    policy: str
    p_policy: float
    std_policy: float
    p_shown: float
    ranking_before: list[tuple[str, float]]
    creative: str = "plain"
    layout: str = "card"
    shown_at: float = field(default_factory=time.time)


class ScoreTimeout(RuntimeError):
    pass


class Engine:
    def __init__(
        self,
        world: World,
        policies: dict[str, Policy],
        features: FeatureSpace | None = None,
        state: ShopperState | None = None,
        ledger: BudgetLedger | None = None,
        sink: DecisionSink | None = None,
        seed: int | None = None,
        pending_cap: int = 50_000,
        propensity_samples: int = 32,
    ) -> None:
        self.world = world
        self.policies = policies
        self.features = features or FeatureSpace(world)
        self.state = state or ShopperState()
        self.ledger = ledger or BudgetLedger()
        self.guardrail = Guardrail()
        self.sessions = SessionStore()
        self.quality = QualityTracker()
        self.breakers: dict[str, CircuitBreaker] = {}
        self._deferred: dict[int, list[tuple[Vec, Offer, bool]]] = {}
        self.deferred_updates = 0
        self.creatives = CreativeBandit(seed or 0)
        self._silos: dict[str, dict[str, Policy]] = {}
        self._orders_seen: OrderedDict[str, None] = OrderedDict()
        self.sink: DecisionSink = sink or NullSink()
        self.rng = np.random.default_rng(seed)
        self.layer = ShopperLayer()
        self.chain = EligibilityChain.from_names(
            list(world.eligibility_rules), RuleEnv(world, self.ledger, self.guardrail)
        )
        self.offers: dict[str, Offer] = dict(world.offers)
        self.pending: OrderedDict[str, Pending] = OrderedDict()
        self.pending_cap = pending_cap
        self.propensity_samples = propensity_samples
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="tme-score")
        self._mu = threading.Lock()

    # ------------------------------------------------------------------ offers (cold start)
    def add_offer(self, offer: Offer) -> None:
        self.features.register_offer(offer.id)
        self.offers[offer.id] = offer
        self.world.offers[offer.id] = offer

    # ------------------------------------------------------------------ context helper
    def build_context(
        self,
        *,
        shopper_id: str,
        retailer_id: str,
        basket_value: float,
        n_items: int,
        categories: tuple[str, ...],
        device: str,
        local_hour: int,
        weekday: int,
        ts: float,
        day: str,
        segment: str | None = None,
        persona: str | None = None,
        placement: str = "confirmation",
        session_id: str | None = None,
        consent: str = "full",
    ) -> DecisionContext:
        r = self.world.retailers[retailer_id]
        hist = self.state.history(shopper_id, ts, r.vertical)
        seg = segment or ("new" if hist.n_orders == 0 else "returning")
        shown: frozenset[str] = frozenset()
        taken: frozenset[str] = frozenset()
        if session_id:
            sess = self.sessions.peek(session_id)
            if sess is not None:
                shown = sess.shown
                taken = frozenset(sess.accepted_categories)
        return DecisionContext(
            shopper_id=shopper_id,
            retailer_id=retailer_id,
            vertical=r.vertical,
            basket_value=basket_value,
            n_items=n_items,
            categories=categories,
            device=device,
            local_hour=local_hour,
            weekday=weekday,
            ts=ts,
            day=day,
            segment=seg,
            persona=persona,
            history=hist,
            placement=placement,
            session_id=session_id,
            session_shown=shown,
            session_accepted_categories=taken,
            consent=consent,
        )

    # ------------------------------------------------------------------ decide
    def _score(
        self,
        policy: Policy,
        X: Vec,
        offers: list[Offer],
        rng: np.random.Generator,
        timeout_ms: float | None,
        t0: float,
    ) -> Scores:
        if timeout_ms is None:
            with policy.lock:
                return policy.score(X, offers, rng)

        def run() -> Scores:
            with policy.lock:
                return policy.score(X, offers, rng)

        remaining = max(timeout_ms - (time.perf_counter() - t0) * 1000.0, 0.5) / 1000.0
        fut = self._pool.submit(run)
        try:
            return fut.result(timeout=remaining)
        except FutureTimeout as exc:
            raise ScoreTimeout from exc

    def pol(self, name: str, retailer_id: str) -> Policy:
        """The policy instance for this retailer: shared across the network, or siloed."""
        base = self.policies[name]
        if self.world.flags.network_learning or not base.learns:
            return base
        silo = self._silos.get(retailer_id)
        if silo is None:
            silo = self._silos[retailer_id] = build_policies(
                self.world, self.features.dim, self.features.schema_hash
            )
        return silo[name]

    def breaker(self, name: str) -> CircuitBreaker:
        b = self.breakers.get(name)
        if b is None:
            b = self.breakers[name] = CircuitBreaker()
        return b

    @staticmethod
    def _sane(scores: Scores, n: int) -> Scores:
        """Reject NaN or wrong-shaped output and clip probabilities away from 0 and 1."""
        for v in (scores.p, scores.std, scores.p_decision):
            if v.shape != (n,) or not np.all(np.isfinite(v)):
                raise ValueError("non-finite or mis-shaped scores")
        scores.p = np.clip(scores.p, 1e-6, 1 - 1e-6)
        scores.p_decision = np.clip(scores.p_decision, 1e-6, 1 - 1e-6)
        if scores.p_samples is not None:
            if not np.all(np.isfinite(scores.p_samples)):
                raise ValueError("non-finite posterior samples")
            scores.p_samples = np.clip(scores.p_samples, 1e-6, 1 - 1e-6)
        return scores

    def _score_tiered(
        self,
        pname: str,
        retailer_id: str,
        X: Vec,
        offers: list[Offer],
        rng: np.random.Generator,
        timeout_ms: float | None,
        t0: float,
    ) -> tuple[Scores, str]:
        """Degrade path: the requested policy, then logistic, then popularity, then a static prior."""
        chain = [pname] + [
            n for n in ("logistic", "popularity") if n != pname and n in self.policies
        ]
        for i, name in enumerate(chain):
            br = self.breaker(name)
            if not br.allow():
                continue
            try:
                sc = self._sane(
                    self._score(
                        self.pol(name, retailer_id),
                        X,
                        offers,
                        rng,
                        timeout_ms if i == 0 else None,
                        t0,
                    ),
                    len(offers),
                )
                br.success()
                return sc, "primary" if i == 0 else name
            except Exception:
                br.failure()
        return self._fallback(offers), "static"

    def _fallback(self, offers: list[Offer]) -> Scores:
        """Cheap static scoring (popularity prior); used when scoring times out or fails."""
        pop = self.policies.get("popularity")
        if pop is not None and pop.name == "popularity":
            p = np.array([getattr(pop, "rate")(o.id) for o in offers])  # noqa: B009
        else:
            p = np.full(len(offers), 0.05)
        return Scores(p=p, std=np.zeros(len(offers)), p_decision=p)

    def decide(
        self,
        ctx: DecisionContext,
        policy_name: str | None = None,
        *,
        order_id: str | None = None,
        source: str = "web",
        rule_version: str | None = None,
        timeout_ms: float | None = None,
        rng: np.random.Generator | None = None,
        explain: bool = True,
        commit: bool = True,
    ) -> Decision:
        """Pick an offer. With commit=False nothing is recorded (what-if scoring for OPE)."""
        t0 = time.perf_counter()
        rng = rng or self.rng
        pname = policy_name or self.world.default_policy
        policy = self.pol(pname, ctx.retailer_id)
        floor = self.world.relevance_floor
        contextual = ctx.consent != "full"
        use_layer = (
            self.world.flags.per_shopper_layer and policy.uses_shopper_layer and not contextual
        )
        # contextual consent: features see no personal history; caps still use the real one
        fctx = (
            dataclasses.replace(ctx, history=ShopperHistory(), segment="new", persona=None)
            if contextual
            else ctx
        )

        # 1. eligibility chain
        cands: list[Candidate] = []
        eligible: list[Offer] = []
        for cand_offer in self.offers.values():
            v = self.chain.evaluate(ctx, cand_offer)
            if v.code in ("placement", "placement_off"):
                continue  # not a candidate for this placement at all
            cands.append(Candidate(cand_offer.id, v.eligible, v.code, v.reason))
            if v.eligible:
                eligible.append(cand_offer)
        cand_by_id = {c.offer_id: c for c in cands}
        t_elig = time.perf_counter()
        t_feat = t_score = t_elig

        fallback_used = False
        tier = "primary"
        choice = Choice(None, 1.0)
        chosen_idx: int | None = None
        scores: Scores | None = None
        X: Vec = np.zeros((0, self.features.dim))
        p_adj = np.zeros(0)
        propensity = 1.0
        explore = False

        if eligible:
            # 2. features  3. scoring (with timeout fallback)
            X = self.features.encode_many(fctx, eligible)
            t_feat = time.perf_counter()
            scores, tier = self._score_tiered(
                pname, ctx.retailer_id, X, eligible, rng, timeout_ms, t0
            )
            fallback_used = tier != "primary"

            t_score = time.perf_counter()
            # 4. per-shopper layer (logit shift per arm)
            deltas = np.zeros(len(eligible))
            if use_layer and not fallback_used:
                deltas = np.array([self.layer.delta(ctx.history, o) for o in eligible])
            p_adj = np.array(
                [adjust_prob(float(p), float(d)) for p, d in zip(scores.p, deltas, strict=True)]
            )
            p_dec = np.array(
                [
                    adjust_prob(float(p), float(d))
                    for p, d in zip(scores.p_decision, deltas, strict=True)
                ]
            )
            std_adj = np.where(
                scores.p * (1 - scores.p) > 1e-12,
                scores.std * (p_adj * (1 - p_adj)) / np.maximum(scores.p * (1 - scores.p), 1e-12),
                scores.std,
            )
            qual = self.quality.vector([o.id for o in eligible])
            payouts = np.array([o.payout for o in eligible]) * qual  # bid x quality
            ev = p_adj * payouts
            ev_dec = p_dec * payouts
            # 5. relevance floor, 6. selection
            is_random = pname == "random" or policy.name == "random"
            # the floor tests the policy's own P(accept); the shopper layer only re-ranks
            mask = np.ones(len(eligible), dtype=bool) if is_random else scores.p >= floor
            pen = self.guardrail.penalty(ctx.retailer_id, ctx.placement, ctx.basket_value)
            if pen > 0 and not is_random:
                mask = mask & (ev_dec > pen)  # not worth the checkout risk
                ev = ev - pen
                ev_dec = ev_dec - pen
            if fallback_used:
                mask = np.ones(len(eligible), dtype=bool)
                choice = Choice(int(np.argmax(ev_dec)), 1.0, False)
            else:
                choice = policy.choose(scores, ev_dec, mask, eligible, rng)
                if scores.p_samples is not None and choice.index is not None:
                    choice.propensity = self._mc_propensity(
                        scores, deltas, payouts, mask, choice.index
                    )
            chosen_idx = choice.index
            propensity = choice.propensity
            explore = choice.explore
            if scores.p_samples is not None and chosen_idx is not None:
                best = int(np.argmax(np.where(mask, ev, -np.inf)))
                explore = chosen_idx != best

            order = np.argsort(-ev)
            for rank, i in enumerate(order, start=1):
                c = cand_by_id[eligible[int(i)].id]
                c.p, c.std, c.ev = float(p_adj[i]), float(std_adj[i]), float(ev[i])
                c.passes_floor = bool(scores.p[i] >= floor)
                c.rank = rank
                c.layer_delta = float(deltas[i])
                c.p_sample = float(p_dec[i])
                c.quality = float(qual[i])
            std_chosen = float(std_adj[chosen_idx]) if chosen_idx is not None else 0.0
        else:
            std_chosen = 0.0

        offer = eligible[chosen_idx] if chosen_idx is not None else None
        contributions: list[dict[str, float | str]] = []
        if explain and offer is not None and chosen_idx is not None:
            try:
                contributions = top_contributions(
                    self.features.names, policy.contributions(X[chosen_idx]), X[chosen_idx]
                )
            except Exception:  # explanation is optional; never fail a checkout for it
                contributions = []
            c = cand_by_id[offer.id]
            if abs(c.layer_delta) > 1e-6:
                contributions.append(
                    {"feature": "your history with this offer", "value": round(c.layer_delta, 3)}
                )

        decision_id = f"dec_{uuid.uuid4().hex[:12]}"
        if commit and offer is not None and chosen_idx is not None:
            adv = self.world.advertisers[offer.advertiser]
            held = self.ledger.reserve(
                decision_id,
                adv.id,
                offer.id,
                ctx.day,
                offer.payout,
                adv.daily_budget,
                offer.daily_budget,
            )
            if (
                not held
            ):  # lost a race for the last of the budget: show nothing rather than overspend
                offer, chosen_idx, explore, propensity = None, None, False, 1.0
                std_chosen = 0.0
                contributions = []
        arm = DEFAULT_ARM
        if offer is not None and self.world.flags.creative_optimization:
            arm = self.creatives.choose(ctx.device)
        sess = None
        if ctx.session_id and commit:
            sess = self.sessions.get_or_create(ctx.session_id, ctx.shopper_id, ctx.retailer_id)
            order_id = order_id or sess.order_id
        order_id = order_id or f"ord_{uuid.uuid4().hex[:12]}"
        latency_ms = (time.perf_counter() - t0) * 1000.0
        d = Decision(
            decision_id=decision_id,
            order_id=order_id,
            offer=offer,
            p_accept=float(p_adj[chosen_idx]) if chosen_idx is not None else 0.0,
            p_std=std_chosen,
            expected_value=float(p_adj[chosen_idx] * offer.payout)
            if (chosen_idx is not None and offer is not None)
            else 0.0,
            propensity=propensity,
            explore=explore,
            fallback_used=fallback_used,
            tier=tier,
            creative=arm[0],
            layout=arm[1],
            policy=pname,
            policy_version=policy.version(),
            latency_ms=latency_ms,
            candidates=cands,
            contributions=contributions,
            signals=signals_used(ctx) if explain else [],
            ctx=ctx,
            n_eligible=len(eligible),
            timings_ms={
                "eligibility": round((t_elig - t0) * 1000.0, 3),
                "features": round((t_feat - t_elig) * 1000.0, 3),
                "scoring": round((t_score - t_feat) * 1000.0, 3),
                "selection": round((time.perf_counter() - t_score) * 1000.0, 3),
            },
        )

        if not commit:
            return d

        # 7. side effects: order + exposure + pending feedback + log
        with self._mu:
            first_for_order = order_id not in self._orders_seen
            self._orders_seen[order_id] = None
            while len(self._orders_seen) > 20000:
                self._orders_seen.popitem(last=False)
        if first_for_order and not contextual:
            self.state.record_order(ctx.shopper_id, ctx.vertical)
        if sess is not None:
            self.sessions.add_decision(
                sess,
                SessionDecision(
                    decision_id, ctx.placement, offer.id if offer else None, None, ctx.ts
                ),
            )
        if offer is not None:
            self.guardrail.record_shown(ctx.retailer_id, ctx.placement)
        if offer is not None and chosen_idx is not None and scores is not None:
            self.state.record_exposure(ctx.shopper_id, offer.id, ctx.ts)
            ranking = sorted(
                (
                    (eligible[i].id, float(p_adj[i] * eligible[i].payout))
                    for i in range(len(eligible))
                ),
                key=lambda t: -t[1],
            )
            with self._mu:
                self.pending[decision_id] = Pending(
                    ctx=ctx,
                    offer=offer,
                    x=X[chosen_idx].copy(),
                    policy=pname,
                    p_policy=float(scores.p[chosen_idx]),
                    p_shown=float(p_adj[chosen_idx]),
                    std_policy=float(scores.std[chosen_idx]),
                    ranking_before=ranking,
                    creative=arm[0],
                    layout=arm[1],
                )
                while len(self.pending) > self.pending_cap:
                    self.pending.popitem(last=False)
        self._log(d, source, rule_version)
        return d

    def _mc_propensity(
        self, scores: Scores, deltas: Vec, payouts: Vec, mask: Any, idx: int
    ) -> float:
        samples = scores.p_samples
        assert samples is not None
        ps = 1.0 / (
            1.0
            + np.exp(
                -(
                    np.log(
                        np.clip(samples, 1e-9, 1 - 1e-9) / (1 - np.clip(samples, 1e-9, 1 - 1e-9))
                    )
                    + deltas
                )
            )
        )
        ev = ps * payouts
        ev = np.where(mask[None, :], ev, -np.inf)
        winners = np.argmax(ev, axis=1)
        return float(max(np.mean(winners == idx), 1.0 / ps.shape[0]))

    def _log(self, d: Decision, source: str, rule_version: str | None) -> None:
        ctx = d.ctx
        self.sink.log_order(
            {
                "order_id": d.order_id,
                "shopper_id": ctx.shopper_id,
                "retailer_id": ctx.retailer_id,
                "vertical": ctx.vertical,
                "basket_value": ctx.basket_value,
                "n_items": ctx.n_items,
                "item_categories": list(ctx.categories),
                "device": ctx.device,
                "local_hour": ctx.local_hour,
                "weekday": ctx.weekday,
                "ts": ctx.ts,
                "segment": ctx.segment,
                "persona": ctx.persona,
                "source": source,
            }
        )
        self.sink.log_decision(
            {
                "decision_id": d.decision_id,
                "order_id": d.order_id,
                "shopper_id": ctx.shopper_id,
                "policy": d.policy,
                "policy_version": d.policy_version,
                "chosen_offer_id": d.offer.id if d.offer else None,
                "p_accept": d.p_accept,
                "p_std": d.p_std,
                "expected_value": d.expected_value,
                "propensity": d.propensity,
                "explore": d.explore,
                "fallback_used": d.fallback_used,
                "candidates": [c.to_dict() for c in d.candidates],
                "latency_ms": d.latency_ms,
                "source": source,
                "rule_version": rule_version,
                "ts": ctx.ts,
                "n_eligible": d.n_eligible,
                "segment": ctx.segment,
                "device": ctx.device,
                "vertical": ctx.vertical,
                "local_hour": ctx.local_hour,
                "placement": ctx.placement,
                "tier": d.tier,
                "session_id": ctx.session_id,
            }
        )

    # ------------------------------------------------------------------ feedback
    def feedback(
        self,
        decision_id: str,
        outcome: str,
        *,
        ts: float | None = None,
        with_diff: bool = True,
        learn: bool = True,
    ) -> dict[str, Any] | None:
        if outcome not in OUTCOMES:
            raise ValueError(f"outcome must be one of {OUTCOMES}")
        with self._mu:
            pend = self.pending.pop(decision_id, None)
        had_hold = self.ledger.settle(decision_id, outcome == "accept" and pend is not None)
        offer_id = pend.offer.id if pend else None
        reward = pend.offer.payout if (pend and outcome == "accept") else 0.0
        ts = ts if ts is not None else (pend.ctx.ts if pend else time.time())
        self.sink.log_feedback(
            {
                "decision_id": decision_id,
                "outcome": outcome,
                "reward": reward,
                "ts": ts,
                "offer_id": offer_id,
            }
        )
        if pend is None:
            return None
        offer, ctx = pend.offer, pend.ctx
        before_aff = {k: ctx.history.affinity.get(k, 0.0) for k in (f"offer:{offer.id}",)}
        policy = self.pol(pend.policy, ctx.retailer_id)
        accepted = outcome == "accept"
        if (
            learn
            and outcome in ("accept", "ignore", "dismiss")
            and self.world.flags.creative_optimization
        ):
            self.creatives.update(ctx.device, (pend.creative, pend.layout), accepted)
        if learn:
            self.quality.record(offer.id, outcome)
        if outcome == "abandon":
            self.guardrail.record_abandon(ctx.retailer_id, ctx.placement)
        if ctx.session_id:
            self.sessions.set_outcome(ctx.session_id, decision_id, outcome)
            sess2 = self.sessions.peek(ctx.session_id)
            if accepted and sess2 is not None:
                sess2.accepted_tags.update(offer.tags)
                sess2.accepted_categories.add(offer.category)
        # global learning
        if policy.learns and learn:
            try:
                self._learn(policy, pend.x, offer, accepted)
            except Exception:  # a broken learner must not break feedback handling
                self.breaker(pend.policy).failure()
        elif pend.policy == "random":
            pass
        # also keep the shared popularity prior fresh for the fallback
        if learn and pend.policy != "popularity" and "popularity" in self.policies:
            self.policies["popularity"].update(pend.x, offer, accepted)
        # per-shopper learning (not under contextual consent)
        if ctx.consent == "full" and learn:
            self.state.add_affinity(
                ctx.shopper_id,
                ShopperLayer.update_deltas(
                    offer, "ignore" if outcome == "abandon" else outcome, pend.p_shown
                ),
            )
        if accepted:
            self.state.record_accept(ctx.shopper_id, offer.id, offer.tags, ts)
            if not had_hold:  # hold expired or never placed: still count the spend
                self.ledger.book(offer.advertiser, ctx.day, offer.payout, offer.id)
        if not with_diff or self.breaker(pend.policy).state != "closed":
            # the learning view re-scores with the model; skip it while the model is unhealthy
            return {"offer_id": offer.id}
        try:
            return self._diff(pend, outcome, before_aff)
        except Exception:  # the learning view is optional; the feedback itself is already recorded
            return {"offer_id": offer.id}

    UPDATE_LOCK_WAIT_S = 0.05
    MAX_DEFERRED_UPDATES = 5000

    def _learn(self, policy: Policy, x: Vec, offer: Offer, accepted: bool) -> None:
        """Apply a model update without ever stalling on a busy (slow or stuck) scorer.

        If the policy lock cannot be taken within a few ms the update is queued and applied,
        in order, by the next update that does get the lock.
        """
        key = id(policy)
        with self._mu:
            queue = self._deferred.setdefault(key, [])
        if not policy.lock.acquire(timeout=self.UPDATE_LOCK_WAIT_S):
            with self._mu:
                if len(queue) < self.MAX_DEFERRED_UPDATES:
                    queue.append((x, offer, accepted))
            self.deferred_updates += 1
            return
        try:
            with self._mu:
                backlog, queue[:] = list(queue), []
            for bx, bo, ba in backlog:
                policy.update(bx, bo, ba)
            policy.update(x, offer, accepted)
        finally:
            policy.lock.release()

    def _diff(self, pend: Pending, outcome: str, before_aff: dict[str, float]) -> dict[str, Any]:
        ctx, offer = pend.ctx, pend.offer
        policy = self.pol(pend.policy, ctx.retailer_id)
        hist = self.state.history(ctx.shopper_id, ctx.ts, ctx.vertical)
        x = pend.x[None, :]
        rng = np.random.default_rng(0)
        if not policy.lock.acquire(timeout=self.UPDATE_LOCK_WAIT_S):
            return {"offer_id": offer.id}  # scorer busy: the learning view is optional
        try:
            sc = policy.score(x, [offer], rng)
        finally:
            policy.lock.release()
        after_aff = hist.affinity.get(f"offer:{offer.id}", 0.0)
        tag_aff = {t: round(hist.affinity.get(f"tag:{t}", 0.0), 3) for t in offer.tags}
        capped = (
            offer.id in hist.converted or hist.exposures_7d.get(offer.id, 0) >= offer.frequency_cap
        )
        # next-order preview: same context, fresh history
        ctx2 = DecisionContext(**{**ctx.__dict__, "history": hist})
        preview = self.preview(ctx2, pend.policy, k=4)
        return {
            "offer_id": offer.id,
            "outcome": outcome,
            "shopper": {
                "before": round(before_aff.get(f"offer:{offer.id}", 0.0), 3),
                "after": round(after_aff, 3),
                "tags": tag_aff,
                "capped": capped,
            },
            "global": {
                "mean_before": round(pend.p_policy, 4),
                "mean_after": round(float(sc.p[0]), 4),
                "std_before": round(pend.std_policy, 4),
                "std_after": round(float(sc.std[0]), 4),
            },
            "ranking_before": [
                {"offer_id": o, "ev": round(e, 3)} for o, e in pend.ranking_before[:4]
            ],
            "next_ranking_preview": preview,
        }

    def preview(self, ctx: DecisionContext, policy_name: str, k: int = 4) -> list[dict[str, Any]]:
        """Rank offers for this context without logging or side effects."""
        policy = self.pol(policy_name, ctx.retailer_id)
        elig = [o for o in self.offers.values() if self.chain.evaluate(ctx, o).eligible]
        if not elig:
            return []
        X = self.features.encode_many(ctx, elig)
        with policy.lock:
            sc = policy.score(X, elig, np.random.default_rng(0))
        use_layer = self.world.flags.per_shopper_layer and policy.uses_shopper_layer
        rows = []
        for o, p in zip(elig, sc.p, strict=True):
            pa = adjust_prob(float(p), self.layer.delta(ctx.history, o)) if use_layer else float(p)
            rows.append({"offer_id": o.id, "p": round(pa, 4), "ev": round(pa * o.payout, 3)})
        rows.sort(key=lambda r: -float(r["ev"]))  # type: ignore[arg-type]
        return rows[:k]
