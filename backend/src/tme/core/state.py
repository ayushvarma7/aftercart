"""In-memory first-party shopper state and advertiser budget ledger (thread-safe).

Persistence is handled by ``tme.storage`` which hydrates this at startup and mirrors writes.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict

from tme.core.context import ShopperHistory

WEEK = 7 * 86400.0
PRUNE_AFTER = 14 * 86400.0


class ShopperState:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._exposures: dict[str, list[tuple[float, str]]] = defaultdict(list)
        self._accepted: dict[str, dict[str, float]] = defaultdict(dict)
        self._accepted_tags: dict[str, set[str]] = defaultdict(set)
        self._affinity: dict[str, dict[str, float]] = defaultdict(dict)
        self._orders: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    # ---- reads
    def n_orders(self, shopper_id: str) -> int:
        with self._lock:
            return sum(self._orders[shopper_id].values()) if shopper_id in self._orders else 0

    def history(self, shopper_id: str, ts: float, vertical: str) -> ShopperHistory:
        with self._lock:
            exp: dict[str, int] = defaultdict(int)
            total = 0
            for t, oid in self._exposures.get(shopper_id, ()):
                if ts - WEEK <= t <= ts:
                    exp[oid] += 1
                    total += 1
            orders = self._orders.get(shopper_id, {})
            return ShopperHistory(
                n_orders=sum(orders.values()),
                orders_in_vertical=orders.get(vertical, 0),
                exposures_7d=dict(exp),
                total_exposures_7d=total,
                converted=frozenset(self._accepted.get(shopper_id, {})),
                accepted_tags=frozenset(self._accepted_tags.get(shopper_id, ())),
                affinity=dict(self._affinity.get(shopper_id, {})),
            )

    def accepted_at(self, shopper_id: str, offer_id: str) -> float | None:
        with self._lock:
            return self._accepted.get(shopper_id, {}).get(offer_id)

    # ---- writes
    def record_order(self, shopper_id: str, vertical: str) -> None:
        with self._lock:
            self._orders[shopper_id][vertical] += 1

    def record_exposure(self, shopper_id: str, offer_id: str, ts: float) -> None:
        with self._lock:
            lst = self._exposures[shopper_id]
            lst.append((ts, offer_id))
            if len(lst) > 64:
                cutoff = ts - PRUNE_AFTER
                self._exposures[shopper_id] = [e for e in lst if e[0] >= cutoff]

    def record_accept(
        self, shopper_id: str, offer_id: str, tags: tuple[str, ...], ts: float
    ) -> None:
        with self._lock:
            self._accepted[shopper_id][offer_id] = ts
            self._accepted_tags[shopper_id].update(tags)

    def add_affinity(self, shopper_id: str, deltas: dict[str, float], clamp: float = 1.5) -> None:
        with self._lock:
            aff = self._affinity[shopper_id]
            for k, d in deltas.items():
                aff[k] = max(-clamp, min(clamp, aff.get(k, 0.0) + d))

    def reset(self, shopper_id: str) -> None:
        with self._lock:
            for store in (
                self._exposures,
                self._accepted,
                self._accepted_tags,
                self._affinity,
                self._orders,
            ):
                store.pop(shopper_id, None)

    def shopper_ids(self) -> set[str]:
        with self._lock:
            return set(self._orders) | set(self._exposures) | set(self._affinity)

    def n_shoppers(self) -> int:
        with self._lock:
            return len(set(self._orders) | set(self._exposures))


class BudgetLedger:
    """Advertiser spend per (advertiser, day). CPA spend is booked when an offer is accepted."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._spent: dict[tuple[str, str], float] = defaultdict(float)
        self._spent_offer: dict[tuple[str, str], float] = defaultdict(float)
        # holds placed when an offer is shown, released or converted when the shopper answers
        self._holds: dict[str, tuple[str, str, str, float, float]] = {}
        self._held: dict[tuple[str, str], float] = defaultdict(float)
        self._held_offer: dict[tuple[str, str], float] = defaultdict(float)

    def spent(self, advertiser_id: str, day: str) -> float:
        with self._lock:
            return self._spent[(advertiser_id, day)]

    def book(
        self, advertiser_id: str, day: str, amount: float, offer_id: str | None = None
    ) -> None:
        with self._lock:
            self._spent[(advertiser_id, day)] += amount
            if offer_id:
                self._spent_offer[(offer_id, day)] += amount

    HOLD_TTL_S = 1800.0

    def committed(self, advertiser_id: str, day: str) -> float:
        """Spent plus currently held: what is already promised for the day."""
        with self._lock:
            return self._spent[(advertiser_id, day)] + self._held[(advertiser_id, day)]

    def committed_offer(self, offer_id: str, day: str) -> float:
        with self._lock:
            return self._spent_offer[(offer_id, day)] + self._held_offer[(offer_id, day)]

    def _drop(self, hold_id: str) -> tuple[str, str, str, float, float] | None:
        h = self._holds.pop(hold_id, None)
        if h is not None:
            adv, offer, day, amount, _ = h
            self._held[(adv, day)] -= amount
            self._held_offer[(offer, day)] -= amount
        return h

    def reserve(
        self,
        hold_id: str,
        advertiser_id: str,
        offer_id: str,
        day: str,
        amount: float,
        adv_cap: float,
        offer_cap: float = 0.0,
        now: float | None = None,
    ) -> bool:
        """Atomically hold ``amount`` if it fits under both caps. Never overspends."""
        t = now if now is not None else time.time()
        with self._lock:
            for hid, h in list(self._holds.items()):  # expire abandoned holds
                if t - h[4] > self.HOLD_TTL_S:
                    self._drop(hid)
            if (
                self._spent[(advertiser_id, day)] + self._held[(advertiser_id, day)] + amount
                > adv_cap
            ):
                return False
            if offer_cap and (
                self._spent_offer[(offer_id, day)] + self._held_offer[(offer_id, day)] + amount
                > offer_cap
            ):
                return False
            self._holds[hold_id] = (advertiser_id, offer_id, day, amount, t)
            self._held[(advertiser_id, day)] += amount
            self._held_offer[(offer_id, day)] += amount
            return True

    def settle(self, hold_id: str, accepted: bool) -> bool:
        """Release the hold; on accept the amount becomes spend."""
        with self._lock:
            h = self._drop(hold_id)
            if h is not None and accepted:
                adv, offer, day, amount, _ = h
                self._spent[(adv, day)] += amount
                self._spent_offer[(offer, day)] += amount
            return h is not None

    def spent_offer(self, offer_id: str, day: str) -> float:
        with self._lock:
            return self._spent_offer[(offer_id, day)]

    def set_spent(self, advertiser_id: str, day: str, amount: float) -> None:
        with self._lock:
            self._spent[(advertiser_id, day)] = amount

    def snapshot(self) -> dict[tuple[str, str], float]:
        with self._lock:
            return dict(self._spent)
