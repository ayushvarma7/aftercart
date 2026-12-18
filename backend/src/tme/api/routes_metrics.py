from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from tme.api.routes_decide import svc
from tme.config import repo_root
from tme.measurement import drift, live

router = APIRouter(prefix="/v1", tags=["metrics"])


def _offers(request: Request) -> dict[str, dict[str, Any]]:
    s = svc(request)
    return {o.id: {"retailer_share": o.retailer_share} for o in s.engine.offers.values()}


@router.get("/metrics/summary")
def summary(request: Request, window: int = 3600, source: str | None = None) -> dict[str, Any]:
    return live.summary(
        svc(request).db, _offers(request), float(window) if window else None, source
    )


@router.get("/metrics/policies")
def policies(request: Request, source: str | None = "crowd") -> list[dict[str, Any]]:
    return live.policy_table(svc(request).db, _offers(request), None, source)


@router.get("/metrics/curves")
def curves(request: Request, bucket: int = 100, source: str | None = "crowd") -> dict[str, Any]:
    return live.curve(svc(request).db, source, bucket)


@router.get("/metrics/segments")
def segments(request: Request, source: str | None = "crowd") -> dict[str, Any]:
    return live.segments(svc(request).db, source)


@router.get("/metrics/drift")
def drift_report(
    request: Request, source: str | None = "crowd", window: int = 6000
) -> dict[str, Any]:
    """PSI of predicted scores (recent half vs earlier half) and live calibration."""
    db = svc(request).db
    where, args = ("AND d.source=?", [source]) if source else ("", [])
    rows = db.query(
        "SELECT d.p_accept AS p, d.tier AS tier, f.outcome AS outcome FROM decisions d"
        " LEFT JOIN feedback f ON f.decision_id=d.decision_id"
        f" WHERE d.chosen_offer_id IS NOT NULL {where} ORDER BY d.seq DESC LIMIT ?",
        [*args, max(200, min(window, 50_000))],
    )[::-1]
    scores = np.array([r["p"] for r in rows], dtype=float)
    half = len(rows) // 2
    paired = [r for r in rows[half:] if r["outcome"] is not None]
    return drift.report(
        scores,
        np.array([r["p"] for r in paired], dtype=float),
        np.array([1.0 if r["outcome"] == "accept" else 0.0 for r in paired]),
        [r["tier"] or "primary" for r in rows[half:]],
    )


@router.get("/metrics/events")
def events(request: Request) -> list[dict[str, Any]]:
    return live.events(svc(request).db)


@router.get("/metrics/cold-start/{offer_id}")
def cold_start(offer_id: str, request: Request) -> dict[str, Any]:
    return live.cold_start(svc(request).db, offer_id)


@router.get("/metrics/stream")
async def stream(request: Request, window: int = 600) -> StreamingResponse:
    s = svc(request)
    offers = _offers(request)

    async def gen() -> AsyncIterator[str]:
        while True:
            if await request.is_disconnected():
                break
            try:
                snap = await asyncio.to_thread(live.summary, s.db, offers, float(window), None)
                yield f"data: {json.dumps(snap)}\n\n"
            except Exception:  # a failing query must not end the stream; clients see a comment
                yield ": degraded\n\n"
            await asyncio.sleep(1.0)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/reports/{name}")
def report(name: str) -> Any:
    """Offline experiment results written by scripts/ (reports/*.json)."""
    if not name.replace("_", "").replace("-", "").isalnum():
        raise HTTPException(400, "bad report name")
    p = Path(repo_root()) / "reports" / f"{name}.json"
    if not p.exists():
        raise HTTPException(404, f"report {name} not generated yet")
    return json.loads(p.read_text())
