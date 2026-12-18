from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from tme_data import download as dl
from tme_data.build import build_processed, shopper_id
from tme_data.clean import clean_lines, to_orders
from tme_data.datacard import render
from tme_data.synth import make_raw_lines
from tme_data.world import RETAILER_OF, VERTICALS


def _build(tmp: Path, seed: int) -> dict[str, object]:
    return build_processed(
        make_raw_lines(3, 200, 1500),
        tmp,
        seed=seed,
        n_crowd=2000,
        source_meta={"source": "synthetic"},
    )


def test_cleaning_drops_dirty_rows() -> None:
    raw = make_raw_lines(3, 100, 300)
    clean, stats = clean_lines(raw)
    assert not clean["invoice"].str.startswith("C").any()
    assert clean["customer_id"].notna().all()
    assert (clean["quantity"] > 0).all() and (clean["price"] > 0).all()
    assert not clean["stock_code"].eq("POST").any()
    assert stats["raw_lines"] > stats["after_dedupe"]
    orders = to_orders(clean)
    assert (orders["basket_value"] > 0).all()
    assert orders["order_idx"].min() == 0


def test_schema(tmp_path: Path) -> None:
    _build(tmp_path, 1)
    crowd = pd.read_parquet(tmp_path / "crowd_contexts.parquet")
    expected = {
        "ctx_id",
        "shopper_id",
        "ts",
        "weekday",
        "local_hour",
        "vertical",
        "retailer_id",
        "basket_value",
        "n_items",
        "categories",
        "device",
        "segment",
        "persona",
        "order_idx",
    }
    assert expected <= set(crowd.columns)
    assert set(crowd["vertical"]) <= set(VERTICALS)
    assert set(crowd["device"]) <= {"mobile", "desktop", "tablet"}
    assert crowd["local_hour"].between(0, 23).all()
    assert crowd["weekday"].between(0, 6).all()
    assert (crowd["basket_value"] > 0).all()
    assert crowd["shopper_id"].str.startswith("shp_").all()
    assert (crowd["ts"].diff().dropna() >= 0).all()
    for rid in RETAILER_OF.values():
        cat = pd.read_parquet(tmp_path / f"catalog_{rid}.parquet")
        assert len(cat) == 24 and (cat["price"] > 0).all()
    personas = json.loads((tmp_path / "personas.json").read_text())
    assert {p["id"] for p in personas} >= {"ayush", "dev"}
    assert [p for p in personas if p["segment"] == "new"][0]["history"] == []


def test_seed_reproducibility(tmp_path: Path) -> None:
    a, b, c = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    _build(a, 5)
    _build(b, 5)
    _build(c, 6)
    for f in ("crowd_contexts.parquet", "shoppers.parquet", "catalog_stagepass.parquet"):
        pd.testing.assert_frame_equal(pd.read_parquet(a / f), pd.read_parquet(b / f))
    assert not pd.read_parquet(a / "crowd_contexts.parquet").equals(
        pd.read_parquet(c / "crowd_contexts.parquet")
    )
    assert (a / "personas.json").read_text() == (b / "personas.json").read_text()


def test_license_metadata_and_datacard(tmp_path: Path) -> None:
    assert dl.LICENSE == "CC BY 4.0"
    assert dl.URL.startswith("https://")
    meta = {
        "source": "uci_online_retail_ii",
        "source_url": dl.URL,
        "license": dl.LICENSE,
        "citation": dl.CITATION,
        "zip_sha256": "0" * 64,
        "zip_bytes": 1,
    }
    m = build_processed(make_raw_lines(3, 100, 400), tmp_path, 1, 500, meta)
    card = render(m)
    assert "CC BY 4.0" in card and "UCI Online Retail II" in card
    synth = render(_build(tmp_path / "s", 1))
    assert "SYNTHETIC FALLBACK" in synth


def test_shopper_ids_are_hashed() -> None:
    sid = shopper_id(12345)
    assert sid.startswith("shp_") and "12345" not in sid
    assert sid == shopper_id(12345)


def test_download_rejects_non_https(tmp_path: Path) -> None:
    import pytest

    with pytest.raises(dl.DownloadError):
        dl.download(tmp_path, url="http://example.com/x.zip")
