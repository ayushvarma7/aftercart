"""Documented synthetic fallback for the raw retail table (same columns as the UCI file).

Used (a) in unit tests and (b) if the UCI download fails. The manifest records
``source: synthetic`` so no result can be mistaken for real-data-derived.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def make_raw_lines(seed: int = 7, n_customers: int = 600, n_orders: int = 5000) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    # heavy-tailed activity: a few customers order a lot
    activity = rng.pareto(1.6, n_customers) + 1
    cust = rng.choice(
        np.arange(10_000, 10_000 + n_customers), size=n_orders, p=activity / activity.sum()
    )
    start = pd.Timestamp("2010-01-04")
    days = rng.integers(0, 700, n_orders)
    secs = rng.integers(8 * 3600, 18 * 3600, n_orders)
    rows = []
    for i in range(n_orders):
        n_lines = int(rng.integers(1, 8))
        ts = start + pd.Timedelta(days=int(days[i]), seconds=int(secs[i]))
        for _ in range(n_lines):
            price = float(np.round(rng.lognormal(1.0, 0.8), 2)) + 0.1
            rows.append(
                (
                    str(500_000 + i),
                    f"{int(rng.integers(10000, 99999))}",
                    "SYNTHETIC ITEM",
                    int(rng.integers(1, 12)),
                    ts,
                    price,
                    float(cust[i]),
                    "United Kingdom",
                )
            )
    # dirty rows so the cleaner is exercised
    rows.append(("C999999", "10001", "CANCELLED", -1, start, 1.0, 10000.0, "United Kingdom"))
    rows.append(("999998", "POST", "POSTAGE", 1, start, 15.0, 10000.0, "United Kingdom"))
    rows.append(("999997", "10002", "NO CUSTOMER", 1, start, 2.0, float("nan"), "United Kingdom"))
    return pd.DataFrame(
        rows,
        columns=[
            "invoice",
            "stock_code",
            "description",
            "quantity",
            "ts",
            "price",
            "customer_id",
            "country",
        ],
    )
