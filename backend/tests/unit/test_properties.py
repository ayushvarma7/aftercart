"""Property-based tests (Hypothesis): invariants that must hold for any input sequence."""

from __future__ import annotations

import math

from hypothesis import given, settings
from hypothesis import strategies as st

from tme.api.hardening import TokenBuckets
from tme.core.state import BudgetLedger
from tme.measurement.sequential import MSPRT

ops = st.lists(
    st.tuples(
        st.sampled_from(["reserve", "settle_yes", "settle_no"]),
        st.integers(0, 9),
        st.floats(0.5, 40.0),
    ),
    max_size=80,
)


@given(ops, st.floats(10.0, 200.0))
@settings(max_examples=150, deadline=None)
def test_ledger_never_exceeds_cap_for_any_operation_sequence(
    seq: list[tuple[str, int, float]], cap: float
) -> None:
    led = BudgetLedger()
    for kind, hid, amount in seq:
        h = f"h{hid}"
        if kind == "reserve":
            led.reserve(h, "adv", "o", "d", amount, cap, now=0.0)
        else:
            led.settle(h, kind == "settle_yes")
        assert led.committed("adv", "d") <= cap + 1e-9
        assert led.spent("adv", "d") >= 0


@given(st.lists(st.floats(-50, 50, allow_nan=False), min_size=1, max_size=400))
@settings(max_examples=100, deadline=None)
def test_msprt_p_value_is_a_probability_and_never_increases(xs: list[float]) -> None:
    t = MSPRT()
    prev = 1.0
    for x in xs:
        s = t.update(x)
        assert 0.0 <= s.p <= 1.0
        assert s.p <= prev + 1e-12
        prev = s.p
        assert not math.isnan(s.mean)
        if math.isfinite(s.lo) and math.isfinite(s.hi):
            assert s.lo <= s.mean <= s.hi


@given(
    st.floats(0.5, 50.0),
    st.floats(1.0, 20.0),
    st.lists(st.floats(0.0, 5.0), min_size=1, max_size=100),
)
def test_token_bucket_never_allows_more_than_burst_plus_refill(
    rate: float, burst: float, gaps: list[float]
) -> None:
    b = TokenBuckets(rate=rate, burst=burst)
    t, allowed = 0.0, 0
    for g in gaps:
        t += g
        if b.take("k", now=t) == 0.0:
            allowed += 1
    assert allowed <= burst + rate * t + 1e-6
