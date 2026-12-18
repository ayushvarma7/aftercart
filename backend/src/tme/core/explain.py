"""Explanation payload: candidate table, feature contributions, signals used."""

from __future__ import annotations

import numpy as np

from tme.core.context import DecisionContext
from tme.core.features import Vec, pretty_feature


def top_contributions(
    names: list[str], contrib: Vec | None, x: Vec, k: int = 8
) -> list[dict[str, float | str]]:
    if contrib is None:
        return []
    # skip bias / pure offer-id terms that carry no story
    skip = {"bias", "logpay", "logb"}
    idx = np.argsort(-np.abs(contrib))
    out: list[dict[str, float | str]] = []
    for i in idx:
        if len(out) >= k or abs(contrib[i]) < 1e-3:
            break
        n = names[int(i)]
        if n in skip or n.startswith("oid="):
            continue
        out.append(
            {"feature": pretty_feature(n, float(x[i])), "value": round(float(contrib[i]), 3)}
        )
    return out


def signals_used(ctx: DecisionContext) -> list[str]:
    s = ["current order", ctx.hour_bucket, ctx.device]
    s.append("weekend" if ctx.weekend else "weekday")
    s.append(f"{ctx.segment} shopper")
    if ctx.persona:
        s.append(f"persona: {ctx.persona.replace('_', ' ')}")
    h = ctx.history
    if h.orders_in_vertical:
        s.append(f"{h.orders_in_vertical} prior {ctx.vertical} order(s)")
    if h.total_exposures_7d:
        s.append(f"{h.total_exposures_7d} offer(s) shown this week")
    if h.converted:
        s.append(f"{len(h.converted)} past accept(s)")
    return s
