"""Built-in eligibility rules."""

from __future__ import annotations

from tme.config import Offer
from tme.core.context import DecisionContext
from tme.core.eligibility.base import OK, RuleEnv, Verdict, register_rule

CONVERSION_COOLDOWN_DAYS = 30
PACING_OVERSPEND = 1.5  # allowed fraction of budget by hour h is min(1, (h+1)/24 * 1.5)


class PlacementMatch:
    name = "placement_match"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        if ctx.placement not in offer.placements:
            return Verdict(False, "placement", f"not a {ctx.placement} offer")
        r = env.world.retailers[ctx.retailer_id]
        if ctx.placement not in r.placements_enabled:
            return Verdict(False, "placement_off", f"{r.name} has {ctx.placement} placements off")
        return OK


class SessionRepeat:
    name = "session_repeat"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        if offer.id in ctx.session_shown:
            return Verdict(False, "session_repeat", "already shown in this session")
        if offer.category in ctx.session_accepted_categories:
            return Verdict(
                False, "session_repeat", f"already took a {offer.category} offer this session"
            )
        return OK


class SessionCap:
    name = "session_cap"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        cap = env.world.retailers[ctx.retailer_id].max_offers_per_session
        if len(ctx.session_shown) >= cap:
            return Verdict(False, "session_cap", f"session cap ({cap} offers)")
        return OK


class CheckoutGuardrail:
    name = "checkout_guardrail"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        r = env.world.retailers[ctx.retailer_id]
        if env.guardrail is not None and env.guardrail.suppressed(
            r.id, ctx.placement, r.max_abandon_rate
        ):
            return Verdict(
                False,
                "guardrail",
                f"checkout guardrail: abandon rate above {r.max_abandon_rate:.1%}",
            )
        return OK


class ActiveOffer:
    name = "active_offer"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        if offer.launched_at and offer.launched_at > ctx.ts + 1:
            return Verdict(False, "not_launched", "not launched yet")
        if offer.paused:
            return Verdict(False, "paused", "campaign paused")
        return OK


class VerticalMatch:
    name = "vertical_match"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        if ctx.vertical not in offer.verticals:
            return Verdict(False, "vertical", f"not offered in {ctx.vertical}")
        return OK


class RetailerExclusion:
    name = "retailer_exclusion"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        r = env.world.retailers[ctx.retailer_id]
        if offer.competitor_category and offer.competitor_category in r.excluded_categories:
            return Verdict(False, "retailer_exclusion", "retailer exclusion (competitor category)")
        if offer.advertiser in r.excluded_advertisers:
            return Verdict(False, "retailer_exclusion", "retailer exclusion (blocked advertiser)")
        return OK


class AlreadyConverted:
    name = "already_converted"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        if offer.id in ctx.history.converted:
            return Verdict(False, "already_converted", "already accepted by this shopper")
        return OK


class FrequencyCap:
    name = "frequency_cap"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        n = ctx.history.exposures_7d.get(offer.id, 0)
        if n >= offer.frequency_cap:
            return Verdict(False, "frequency_cap", f"frequency cap ({n} in 7d)")
        return OK


class Budget:
    name = "budget"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        adv = env.world.advertisers[offer.advertiser]
        if offer.daily_budget and (
            env.ledger.committed_offer(offer.id, ctx.day) + offer.payout > offer.daily_budget
        ):
            return Verdict(False, "budget", "campaign daily budget exhausted")
        remaining = adv.daily_budget - env.ledger.committed(adv.id, ctx.day)
        if remaining < offer.payout:
            return Verdict(False, "budget", "advertiser daily budget exhausted")
        return OK


class Pacing:
    name = "pacing"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        adv = env.world.advertisers[offer.advertiser]
        allowed = adv.daily_budget * min(1.0, (ctx.local_hour + 1) / 24.0 * PACING_OVERSPEND)
        if env.ledger.spent(adv.id, ctx.day) + offer.payout > allowed:
            return Verdict(False, "pacing", "advertiser pacing (spend ahead of schedule)")
        return OK


for _cls in (
    PlacementMatch,
    SessionRepeat,
    SessionCap,
    CheckoutGuardrail,
    ActiveOffer,
    VerticalMatch,
    RetailerExclusion,
    AlreadyConverted,
    FrequencyCap,
    Budget,
    Pacing,
):
    register_rule(_cls.name)(_cls)
