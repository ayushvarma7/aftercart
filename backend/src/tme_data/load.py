"""Read the raw Online Retail II workbook into a normalised line-item frame."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

RAW_COLUMNS = {
    "Invoice": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "ts",
    "Price": "price",
    "Customer ID": "customer_id",
    "Country": "country",
}


def read_workbook(xlsx_path: Path) -> pd.DataFrame:
    sheets = pd.read_excel(xlsx_path, sheet_name=None, engine="openpyxl")
    frames = []
    for name, df in sheets.items():
        missing = set(RAW_COLUMNS) - set(df.columns)
        if missing:
            raise ValueError(f"sheet {name!r} missing columns {sorted(missing)}")
        frames.append(df[list(RAW_COLUMNS)].rename(columns=RAW_COLUMNS))
    return pd.concat(frames, ignore_index=True)


def load_lines(raw_dir: Path, cache: bool = True) -> pd.DataFrame:
    """Line items. Cached as parquet beside the raw file (reading xlsx is slow)."""
    cache_path = raw_dir / "lines.parquet"
    xlsx = raw_dir / "online_retail_II.xlsx"
    if cache and cache_path.exists() and cache_path.stat().st_mtime >= xlsx.stat().st_mtime:
        return pd.read_parquet(cache_path)
    df = read_workbook(xlsx)
    df["invoice"] = df["invoice"].astype(str)
    df["stock_code"] = df["stock_code"].astype(str)
    df["description"] = df["description"].astype(str)
    if cache:
        df.to_parquet(cache_path)
    return df
