"""Built-in eligibility rules."""

from __future__ import annotations

from tme.config import Offer
from tme.core.context import DecisionContext
from tme.core.eligibility.base import OK, RuleEnv, Verdict, register_rule

CONVERSION_COOLDOWN_DAYS = 30
PACING_OVERSPEND = 1.5  # allowed fraction of budget by hour h is min(1, (h+1)/24 * 1.5)


class ActiveOffer:
    name = "active_offer"

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict:
        if offer.launched_at and offer.launched_at > ctx.ts + 1:
            return Verdict(False, "not_launched", "not launched yet")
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
        remaining = adv.daily_budget - env.ledger.spent(adv.id, ctx.day)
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
    ActiveOffer,
    VerticalMatch,
    RetailerExclusion,
    AlreadyConverted,
    FrequencyCap,
    Budget,
    Pacing,
):
    register_rule(_cls.name)(_cls)
