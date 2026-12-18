"""Cleaning rules for Online Retail II line items (documented in DATA_CARD)."""

from __future__ import annotations

import pandas as pd

PRODUCT_CODE = r"^\d{5}"  # real products start with a 5-digit code; others are fees/postage/etc.


def clean_lines(lines: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    stats: dict[str, int] = {"raw_lines": len(lines)}
    df = lines.copy()
    df = df[df["customer_id"].notna()]
    stats["after_drop_missing_customer"] = len(df)
    df = df[~df["invoice"].astype(str).str.startswith("C")]
    stats["after_drop_cancellations"] = len(df)
    df = df[(df["quantity"] > 0) & (df["price"] > 0)]
    stats["after_drop_nonpositive"] = len(df)
    df = df[df["stock_code"].astype(str).str.match(PRODUCT_CODE)]
    stats["after_drop_non_product_codes"] = len(df)
    df = df.drop_duplicates(["invoice", "stock_code", "quantity", "price", "customer_id"])
    stats["after_dedupe"] = len(df)
    df = df.assign(
        customer_id=df["customer_id"].astype("int64"),
        ts=pd.to_datetime(df["ts"]),
        line_value=df["quantity"] * df["price"],
    )
    return df, stats


def to_orders(clean: pd.DataFrame) -> pd.DataFrame:
    g = clean.groupby("invoice", sort=False)
    orders = g.agg(
        customer_id=("customer_id", "first"),
        ts=("ts", "min"),
        basket_value=("line_value", "sum"),
        n_items=("quantity", "sum"),
    ).reset_index()
    orders = (
        orders[orders["basket_value"] > 0].sort_values(["ts", "invoice"]).reset_index(drop=True)
    )
    orders["order_idx"] = orders.groupby("customer_id").cumcount()
    return orders
