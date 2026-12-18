"""Checkout sessions: what was shown and answered at each placement, so later placements know.

A session spans cart -> payment -> confirmation -> order status for one order. The engine reads
it to avoid repeating an offer and to cap how many offers one shopper sees per session.
"""

from __future__ import annotations

import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field

MAX_SESSIONS = 5000


@dataclass
class SessionDecision:
    decision_id: str
    placement: str
    offer_id: str | None
    outcome: str | None = None
    ts: float = 0.0


@dataclass
class Session:
    session_id: str
    order_id: str
    shopper_id: str
    retailer_id: str
    decisions: list[SessionDecision] = field(default_factory=list)
    accepted_tags: set[str] = field(default_factory=set)
    accepted_categories: set[str] = field(default_factory=set)
    order_recorded: bool = False

    @property
    def shown(self) -> frozenset[str]:
        return frozenset(d.offer_id for d in self.decisions if d.offer_id)

    @property
    def n_shown(self) -> int:
        return len(self.shown)


class SessionStore:
    def __init__(self) -> None:
        self._mu = threading.RLock()
        self._s: OrderedDict[str, Session] = OrderedDict()

    def get_or_create(self, session_id: str, shopper_id: str, retailer_id: str) -> Session:
        with self._mu:
            s = self._s.get(session_id)
            if s is None:
                s = Session(session_id, f"ord_{uuid.uuid4().hex[:12]}", shopper_id, retailer_id)
                self._s[session_id] = s
                while len(self._s) > MAX_SESSIONS:
                    self._s.popitem(last=False)
            return s

    def peek(self, session_id: str) -> Session | None:
        with self._mu:
            return self._s.get(session_id)

    def add_decision(self, s: Session, d: SessionDecision) -> None:
        with self._mu:
            s.decisions.append(d)

    def set_outcome(self, session_id: str, decision_id: str, outcome: str) -> None:
        with self._mu:
            s = self._s.get(session_id)
            if s:
                for d in s.decisions:
                    if d.decision_id == decision_id:
                        d.outcome = outcome
