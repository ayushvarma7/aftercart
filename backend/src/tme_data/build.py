"""Build processed artifacts: shoppers, crowd contexts, catalogs, personas, manifest.

    python -m tme_data.build [--synthetic] [--seed 7] [--n-crowd 100000]

Everything here is deterministic given (source data, seed).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from tme.config import data_dir
from tme_data import world as W
from tme_data.clean import clean_lines, to_orders
from tme_data.synth import make_raw_lines

DEFAULT_SEED = 7
DEFAULT_N_CROWD = 100_000


def shopper_id(customer_id: int) -> str:
    h = hashlib.sha256(f"{W.ID_SALT}:{customer_id}".encode()).hexdigest()
    return f"shp_{h[:10]}"


def build_shoppers(orders: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    g = orders.groupby("customer_id")
    sh = g.agg(
        n_orders=("invoice", "count"),
        median_basket=("basket_value", "median"),
        first_ts=("ts", "min"),
        last_ts=("ts", "max"),
    ).reset_index()
    n = len(sh)
    mix = rng.dirichlet(np.full(len(W.VERTICALS), 0.5), size=n)
    sh["shopper_id"] = [shopper_id(int(c)) for c in sh["customer_id"]]
    for i, v in enumerate(W.VERTICALS):
        sh[f"mix_{v}"] = mix[:, i]
    dev = rng.choice(list(W.DEVICE_MIX), size=n, p=list(W.DEVICE_MIX.values()))
    sh["device_pref"] = dev
    dom = np.array(W.VERTICALS)[mix.argmax(axis=1)]
    basket_pct = sh["median_basket"].rank(pct=True).to_numpy()
    persona: list[str | None] = []
    for d, bp, r in zip(dom, basket_pct, rng.random(n), strict=True):
        if r < 0.25:
            persona.append(None)
        elif d == "ticketing":
            persona.append("concertgoer")
        elif d == "travel":
            persona.append("business_traveler")
        elif d == "food":
            persona.append("family")
        else:
            persona.append("student" if bp < 0.5 else "bargain_hunter")
    sh["persona"] = persona
    return sh.drop(columns=["customer_id"]).assign(customer_key=g.size().index.to_numpy())


def build_crowd(
    orders: pd.DataFrame, shoppers: pd.DataFrame, rng: np.random.Generator, n: int
) -> pd.DataFrame:
    quant = orders["basket_value"].rank(pct=True).to_numpy()
    sh_idx = shoppers.set_index("customer_key")
    pick = rng.integers(0, len(orders), size=n)
    o = orders.iloc[pick].reset_index(drop=True)
    q = quant[pick]
    cust = o["customer_id"].to_numpy()
    s = sh_idx.loc[cust]
    mixcols = [f"mix_{v}" for v in W.VERTICALS]
    mix = s[mixcols].to_numpy()
    cum = mix.cumsum(axis=1)
    u = rng.random(n)[:, None]
    vert_idx = (u > cum).sum(axis=1).clip(0, len(W.VERTICALS) - 1)
    vertical = np.array(W.VERTICALS)[vert_idx]

    basket = np.zeros(n)
    hour = np.zeros(n, dtype=int)
    for v in W.VERTICALS:
        m = vertical == v
        if m.any():
            basket[m] = W.map_basket(q[m], v)
            hour[m] = W.sample_hours(rng, v, int(m.sum()))
    date = o["ts"].dt.normalize()
    ts = (
        date + pd.to_timedelta(hour, unit="h") + pd.to_timedelta(rng.integers(0, 3600, n), unit="s")
    )
    pref = s["device_pref"].to_numpy()
    switch = rng.random(n) < 0.15
    alt = rng.choice(list(W.DEVICE_MIX), size=n)
    device = np.where(switch, alt, pref)

    cats = []
    for v in vertical:
        pool = W.CATEGORIES[W.RETAILER_OF[v]]
        k = int(rng.integers(1, 3))
        cats.append(json.dumps(sorted(rng.choice(pool, size=k, replace=False).tolist())))
    n_items = np.clip(np.rint(o["n_items"].to_numpy() ** 0.5), 1, 6).astype(int)

    df = pd.DataFrame(
        {
            "shopper_id": s["shopper_id"].to_numpy(),
            "ts": ((ts - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)).to_numpy(),
            "weekday": date.dt.day_of_week.to_numpy(),
            "local_hour": hour,
            "vertical": vertical,
            "retailer_id": [W.RETAILER_OF[v] for v in vertical],
            "basket_value": basket,
            "n_items": n_items,
            "categories": cats,
            "device": device,
            "segment": np.where(o["order_idx"].to_numpy() == 0, "new", "returning"),
            "persona": s["persona"].to_numpy(),
            "order_idx": o["order_idx"].to_numpy(),
        }
    )
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)
    df.insert(0, "ctx_id", np.arange(len(df)))
    return df


def build_catalog(clean: pd.DataFrame, rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    unit = clean["price"].to_numpy()
    out: dict[str, pd.DataFrame] = {}
    for vertical, rid in W.RETAILER_OF.items():
        cats = W.CATEGORIES[rid]
        a, b = W.NAME_PARTS[rid]
        rows = []
        for i in range(24):
            cat = cats[i % len(cats)]
            q = float((unit < rng.choice(unit)).mean())
            med, sigma = W.PRICE_PROFILE[vertical]
            # single-item price is a fraction of a typical basket
            price = float(W.map_basket(np.array([q]), vertical)[0]) * 0.6
            price = max(round(price, 2), W.price_floor(vertical), 4.0)
            name = f"{a[i % len(a)]} {b[(i * 5 + i // len(a)) % len(b)]}"
            rows.append(
                {
                    "product_id": f"{W.PRODUCT_PREFIX[rid]}_{i + 100}",
                    "name": name,
                    "category": cat,
                    "price": round(price, 2),
                    "retailer_id": rid,
                }
            )
        out[rid] = pd.DataFrame(rows)
    return out


def build_personas(
    orders: pd.DataFrame, shoppers: pd.DataFrame, rng: np.random.Generator
) -> list[dict[str, Any]]:
    """Demo personas backed by real customers' cadence (not their identities)."""
    specs = [
        ("ayush", "Ayush", "concertgoer", "returning", "ticketing", "mobile"),
        ("dev", "Dev", None, "new", None, "mobile"),
        ("jessica", "Jessica", "business_traveler", "returning", "travel", "desktop"),
        ("sam", "Sam", "student", "returning", "apparel", "mobile"),
        ("lena", "Lena", "family", "returning", "food", "desktop"),
        ("jo", "Jo", "bargain_hunter", "returning", "electronics", "tablet"),
    ]
    by_cust = orders.groupby("customer_id")
    counts = by_cust.size()
    last_ts = orders["ts"].max()
    used: set[int] = set()
    personas: list[dict[str, Any]] = []
    for pid, name, persona, segment, vert, device in specs:
        history: list[dict[str, Any]] = []
        if segment == "returning":
            eligible = shoppers[(shoppers["persona"] == persona) & (shoppers["n_orders"] >= 4)]
            eligible = eligible[~eligible["customer_key"].isin(used)]
            if eligible.empty:
                eligible = shoppers[shoppers["n_orders"] >= 4]
            row = eligible.iloc[int(rng.integers(0, len(eligible)))]
            ck = int(row["customer_key"])
            used.add(ck)
            their = by_cust.get_group(ck).tail(6)
            q = orders["basket_value"].rank(pct=True).loc[their.index].to_numpy()
            for (_, o), qq in zip(their.iterrows(), q, strict=True):
                v = vert if (vert and rng.random() < 0.75) else str(rng.choice(W.VERTICALS))
                days_ago = max(1, int((last_ts - o["ts"]).days % 60) + 1)
                history.append(
                    {
                        "vertical": v,
                        "basket_value": float(W.map_basket(np.array([qq]), v)[0]),
                        "local_hour": int(W.sample_hours(rng, v, 1)[0]),
                        "weekday": int(o["ts"].weekday()),
                        "device": device,
                        "days_ago": days_ago,
                    }
                )
            history.sort(key=lambda h: -h["days_ago"])
        personas.append(
            {
                "id": pid,
                "name": name,
                "persona": persona,
                "segment": segment,
                "device": device,
                "shopper_id": f"shp_demo_{pid}",
                "history": history,
            }
        )
    _ = counts
    return personas


def build_processed(
    lines: pd.DataFrame,
    out_dir: Path,
    seed: int = DEFAULT_SEED,
    n_crowd: int = DEFAULT_N_CROWD,
    source_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    clean, stats = clean_lines(lines)
    orders = to_orders(clean)
    shoppers = build_shoppers(orders, rng)
    crowd = build_crowd(orders, shoppers, rng, n_crowd)
    catalog = build_catalog(clean, rng)
    personas = build_personas(orders, shoppers, rng)

    shoppers.drop(columns=["customer_key"]).to_parquet(out_dir / "shoppers.parquet")
    crowd.to_parquet(out_dir / "crowd_contexts.parquet")
    for rid, df in catalog.items():
        df.to_parquet(out_dir / f"catalog_{rid}.parquet")
    (out_dir / "personas.json").write_text(json.dumps(personas, indent=1))

    manifest: dict[str, Any] = {
        "seed": seed,
        "source": source_meta or {"source": "unknown"},
        "cleaning": stats,
        "n_orders": len(orders),
        "n_shoppers": len(shoppers),
        "n_crowd_contexts": len(crowd),
        "crowd_stats": {
            "device_share": crowd["device"].value_counts(normalize=True).round(4).to_dict(),
            "segment_share": crowd["segment"].value_counts(normalize=True).round(4).to_dict(),
            "vertical_share": crowd["vertical"].value_counts(normalize=True).round(4).to_dict(),
            "basket_median_by_vertical": crowd.groupby("vertical")["basket_value"]
            .median()
            .round(2)
            .to_dict(),
            "ts_min": int(crowd["ts"].min()),
            "ts_max": int(crowd["ts"].max()),
        },
        "orders_per_shopper": {
            "median": float(shoppers["n_orders"].median()),
            "p90": float(shoppers["n_orders"].quantile(0.9)),
            "max": int(shoppers["n_orders"].max()),
        },
        "files": sorted(p.name for p in out_dir.iterdir() if p.name != "data_manifest.json"),
    }
    (out_dir / "data_manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true", help="use the synthetic fallback generator")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--n-crowd", type=int, default=DEFAULT_N_CROWD)
    ap.add_argument("--if-missing", action="store_true", help="skip when outputs already exist")
    ap.add_argument("--data-dir", type=Path, default=None)
    ap.add_argument("--datacard", type=Path, default=None, help="write the data card here")
    args = ap.parse_args(argv)
    root = args.data_dir or data_dir()
    out = root / "processed"
    if args.if_missing and (out / "data_manifest.json").exists():
        print("processed data present; skipping")
        return 0

    meta: dict[str, Any]
    lines: pd.DataFrame
    if args.synthetic:
        lines, meta = make_raw_lines(args.seed), {"source": "synthetic", "reason": "requested"}
    else:
        from tme_data.download import DownloadError, download
        from tme_data.load import load_lines

        try:
            meta = {"source": "uci_online_retail_ii", **download(root / "raw")}
            lines = load_lines(root / "raw")
        except (DownloadError, ValueError, OSError) as exc:
            print(
                f"WARNING: real data unavailable ({exc}); using the documented synthetic fallback"
            )
            lines = make_raw_lines(args.seed)
            meta = {"source": "synthetic", "reason": f"download or parse failed: {exc}"}
    manifest = build_processed(lines, out, args.seed, args.n_crowd, meta)
    print(json.dumps({k: manifest[k] for k in ("source", "n_orders", "n_shoppers")}, indent=1))
    if args.datacard:
        from tme_data.datacard import render

        args.datacard.write_text(render(manifest))
        print(f"wrote {args.datacard}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
