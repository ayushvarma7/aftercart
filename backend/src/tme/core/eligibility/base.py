"""Pluggable eligibility rule chain. Add a rule with ``@register_rule("name")``."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from tme.config import Offer, World
from tme.core.context import DecisionContext
from tme.core.guardrail import Guardrail
from tme.core.state import BudgetLedger


@dataclass(frozen=True)
class Verdict:
    eligible: bool
    code: str = ""
    reason: str = ""


OK = Verdict(True)


@dataclass
class RuleEnv:
    world: World
    ledger: BudgetLedger
    guardrail: Guardrail | None = None


class EligibilityRule(Protocol):
    name: str

    def check(self, ctx: DecisionContext, offer: Offer, env: RuleEnv) -> Verdict: ...


_REGISTRY: dict[str, Callable[[], EligibilityRule]] = {}


def register_rule(
    name: str,
) -> Callable[[Callable[[], EligibilityRule]], Callable[[], EligibilityRule]]:
    def deco(factory: Callable[[], EligibilityRule]) -> Callable[[], EligibilityRule]:
        _REGISTRY[name] = factory
        return factory

    return deco


def available_rules() -> list[str]:
    return sorted(_REGISTRY)


class EligibilityChain:
    """Runs rules in order; the first failing rule explains why an offer was filtered."""

    def __init__(self, rules: Sequence[EligibilityRule], env: RuleEnv) -> None:
        self.rules = list(rules)
        self.env = env

    @classmethod
    def from_names(cls, names: Sequence[str], env: RuleEnv) -> EligibilityChain:
        unknown = [n for n in names if n not in _REGISTRY]
        if unknown:
            raise ValueError(f"unknown eligibility rules {unknown}; available {available_rules()}")
        return cls([_REGISTRY[n]() for n in names], env)

    def evaluate(self, ctx: DecisionContext, offer: Offer) -> Verdict:
        for rule in self.rules:
            v = rule.check(ctx, offer, self.env)
            if not v.eligible:
                return v
        return OK
