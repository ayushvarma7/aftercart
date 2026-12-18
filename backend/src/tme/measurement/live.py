"""Live metrics computed from the SQLite decision log (insights page, SSE)."""

from __future__ import annotations

import json
import math
import time
from typing import Any

import numpy as np

from tme.storage.db import Database

BASE = (
    "SELECT d.decision_id, d.policy, d.source, d.chosen_offer_id AS offer, d.explore, d.latency_ms,"
    " d.segment, d.device, d.vertical, d.local_hour, d.seq, d.rule_version, d.fallback_used,"
    " COALESCE(f.reward,0) AS reward, f.outcome AS outcome"
    " FROM decisions d LEFT JOIN feedback f USING(decision_id)"
)


def _rows(
    db: Database, window_s: float | None, source: str | None, limit: int = 200_000
) -> list[dict[str, Any]]:
    where: list[str] = []
    params: list[Any] = []
    if window_s:
        where.append("d.logged_at >= ?")
        params.append(time.time() - window_s)
    if source:
        where.append("d.source = ?")
        params.append(source)
    sql = BASE + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY d.seq DESC LIMIT ?"
    rows = db.query(sql, [*params, limit])
    rows.reverse()
    return rows


def _share(offers: dict[str, dict[str, Any]], oid: str | None) -> float:
    return float(offers[oid]["retailer_share"]) if oid and oid in offers else 0.0


def _mean_ci(x: np.ndarray[Any, Any]) -> tuple[float, float, float]:
    n = len(x)
    if n == 0:
        return 0.0, 0.0, 0.0
    m = float(x.mean())
    se = float(x.std(ddof=1) / math.sqrt(n)) if n > 1 else 0.0
    return m, m - 1.96 * se, m + 1.96 * se


def summary(
    db: Database,
    offers: dict[str, dict[str, Any]],
    window_s: float | None = 3600,
    source: str | None = None,
) -> dict[str, Any]:
    rows = _rows(db, window_s, source)
    n = len(rows)
    if n == 0:
        return {"n_decisions": 0, "window_s": window_s, "ts": time.time()}
    reward = np.array([r["reward"] for r in rows], float)
    accept = np.array([r["outcome"] == "accept" for r in rows])
    dismiss = np.array([r["outcome"] == "dismiss" for r in rows])
    shown = np.array([r["offer"] is not None for r in rows])
    explore = np.array([bool(r["explore"]) for r in rows])
    lat = np.array([r["latency_ms"] for r in rows], float)
    share = np.array([_share(offers, r["offer"]) for r in rows])
    mix: dict[str, int] = {}
    for r in rows:
        if r["offer"]:
            mix[r["offer"]] = mix.get(r["offer"], 0) + 1
    return {
        "n_decisions": n,
        "window_s": window_s,
        "ts": time.time(),
        "accept_rate": float(accept.mean()),
        "dismiss_rate": float(dismiss.mean()),
        "show_nothing_rate": float((~shown).mean()),
        "explore_share": float(explore.mean()),
        "rpt": float(reward.mean()),
        "retailer_revenue_pt": float((reward * share).mean()),
        "platform_revenue_pt": float((reward * (1 - share)).mean()),
        "p50_ms": float(np.percentile(lat, 50)),
        "p95_ms": float(np.percentile(lat, 95)),
        "p99_ms": float(np.percentile(lat, 99)),
        "fallback_rate": float(np.mean([bool(r["fallback_used"]) for r in rows])),
        "offer_mix": mix,
    }


def policy_table(
    db: Database,
    offers: dict[str, dict[str, Any]],
    window_s: float | None = None,
    source: str | None = "crowd",
) -> list[dict[str, Any]]:
    rows = _rows(db, window_s, source)
    by: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by.setdefault(r["policy"], []).append(r)
    out: list[dict[str, Any]] = []
    base: float | None = None
    for pol, rs in by.items():
        rew = np.array([r["reward"] for r in rs], float)
        acc = np.array([r["outcome"] == "accept" for r in rs], float)
        m, lo, hi = _mean_ci(rew)
        am, alo, ahi = _mean_ci(acc)
        out.append(
            {
                "policy": pol,
                "n": len(rs),
                "rpt": m,
                "rpt_lo": lo,
                "rpt_hi": hi,
                "accept_rate": am,
                "accept_lo": alo,
                "accept_hi": ahi,
            }
        )
        if pol == "random":
            base = m
    for o in out:
        o["lift_vs_random"] = (float(o["rpt"]) / base - 1.0) if base else None
    out.sort(key=lambda o: -float(o["rpt"]))
    return out


def curve(
    db: Database, source: str | None = "crowd", bucket: int = 100, window_s: float | None = None
) -> dict[str, Any]:
    """Rolling RPT / accept / explore share per policy against decision index, plus regret."""
    where = "WHERE d.source = ?" if source else ""
    params: list[Any] = [source] if source else []
    sql = (
        BASE.replace(
            "FROM decisions d",
            ", t.oracle_ev AS oracle_ev, t.chosen_true_ev AS chosen_true_ev FROM decisions d",
        )
        + " LEFT JOIN sim_truth t USING(decision_id) "
        + where
        + " ORDER BY d.seq"
    )
    rows = db.query(sql, params)
    series: dict[str, dict[str, list[Any]]] = {}
    by: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by.setdefault(r["policy"], []).append(r)
    for pol, rs in by.items():
        xs, rpt, acc, expl, regret, cum = [], [], [], [], [], []
        total_regret = 0.0
        for i in range(0, len(rs), bucket):
            chunk = rs[i : i + bucket]
            if len(chunk) < bucket // 2:
                continue
            xs.append(i + len(chunk))
            rpt.append(float(np.mean([c["reward"] for c in chunk])))
            acc.append(float(np.mean([c["outcome"] == "accept" for c in chunk])))
            expl.append(float(np.mean([bool(c["explore"]) for c in chunk])))
            reg = [
                (c["oracle_ev"] or 0.0) - (c["chosen_true_ev"] or 0.0)
                for c in chunk
                if c["oracle_ev"] is not None
            ]
            total_regret += float(np.sum(reg)) if reg else 0.0
            regret.append(float(np.mean(reg)) if reg else 0.0)
            cum.append(total_regret)
        series[pol] = {
            "x": xs,
            "rpt": rpt,
            "accept": acc,
            "explore": expl,
            "regret": regret,
            "cum_regret": cum,
        }
    return {"bucket": bucket, "series": series}


def segments(
    db: Database, source: str | None = "crowd", window_s: float | None = None
) -> dict[str, list[dict[str, Any]]]:
    rows = _rows(db, window_s, source)

    def hb(h: int) -> str:
        return (
            "morning"
            if 5 <= h < 12
            else "afternoon"
            if h < 17 and h >= 12
            else "evening"
            if 17 <= h < 23
            else "night"
        )

    out: dict[str, list[dict[str, Any]]] = {}
    for dim, fn in (
        ("device", lambda r: r["device"]),
        ("vertical", lambda r: r["vertical"]),
        ("segment", lambda r: r["segment"]),
        ("time", lambda r: hb(int(r["local_hour"] or 0))),
    ):
        groups: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            groups.setdefault(str(fn(r)), []).append(r)
        out[dim] = sorted(
            [
                {
                    "key": k,
                    "n": len(v),
                    "accept_rate": float(np.mean([x["outcome"] == "accept" for x in v])),
                    "rpt": float(np.mean([x["reward"] for x in v])),
                }
                for k, v in groups.items()
            ],
            key=lambda d: d["key"],
        )
    return out


def events(db: Database) -> list[dict[str, Any]]:
    rows = db.query("SELECT kind, payload, created_at, seq FROM events ORDER BY id")
    for r in rows:
        r["payload"] = json.loads(r["payload"])
    return rows


def cold_start(db: Database, offer_id: str, bucket: int = 50) -> dict[str, Any]:
    """Rank of a newly launched offer among eligible candidates, by impression-opportunity."""
    rows = db.query(
        "SELECT seq, candidates, chosen_offer_id FROM decisions WHERE source='crowd' ORDER BY seq"
    )
    xs, ranks, shown = [], [], []
    seen = 0
    cur_r: list[int] = []
    cur_s: list[int] = []
    for r in rows:
        for c in json.loads(r["candidates"]):
            if c["offer_id"] == offer_id and c.get("eligible") and c.get("rank"):
                seen += 1
                cur_r.append(int(c["rank"]))
                cur_s.append(int(r["chosen_offer_id"] == offer_id))
                if seen % bucket == 0:
                    xs.append(seen)
                    ranks.append(float(np.mean(cur_r)))
                    shown.append(float(np.mean(cur_s)))
                    cur_r, cur_s = [], []
    return {"offer_id": offer_id, "opportunities": xs, "mean_rank": ranks, "share_shown": shown}


def offer_stats(db: Database) -> dict[str, dict[str, Any]]:
    rows = db.query(
        "SELECT d.chosen_offer_id AS offer, COUNT(*) AS shown,"
        " SUM(CASE WHEN f.outcome='accept' THEN 1 ELSE 0 END) AS accepts,"
        " SUM(CASE WHEN f.outcome='dismiss' THEN 1 ELSE 0 END) AS dismisses,"
        " COALESCE(SUM(f.reward),0) AS revenue"
        " FROM decisions d LEFT JOIN feedback f USING(decision_id)"
        " WHERE d.chosen_offer_id IS NOT NULL GROUP BY 1"
    )
    return {r["offer"]: r for r in rows}
