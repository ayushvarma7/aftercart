"""Thin proxy to the simulator control interface (wired by the composition root)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from tme.api import schemas as S
from tme.api.routes_decide import svc

router = APIRouter(prefix="/v1/sim", tags=["simulation"])


def _sim(request: Request) -> Any:
    sim = svc(request).sim
    if sim is None:
        raise HTTPException(501, "simulator not attached to this server")
    return sim


@router.get("/status")
def status(request: Request) -> dict[str, Any]:
    sim = svc(request).sim
    return sim.status() if sim else {"available": False}


@router.post("/crowd", response_model=S.SimJob)
def crowd(req: S.CrowdRequest, request: Request) -> dict[str, Any]:
    s = svc(request)
    if req.policy not in s.engine.policies:
        raise HTTPException(422, f"unknown policy {req.policy}")
    return _sim(request).start_crowd(req.n, req.policy, req.rule_version)  # type: ignore[no-any-return]


@router.get("/jobs/{job_id}", response_model=S.SimJob)
def job(job_id: str, request: Request) -> dict[str, Any]:
    j = _sim(request).job(job_id)
    if j is None:
        raise HTTPException(404, "unknown job")
    return j  # type: ignore[no-any-return]


@router.post("/drift")
def drift(req: S.DriftRequest, request: Request) -> dict[str, Any]:
    try:
        return _sim(request).set_rule(req.rule_version)  # type: ignore[no-any-return]
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/cold-start")
def cold_start(req: S.ColdStartRequest, request: Request) -> dict[str, Any]:
    try:
        return _sim(request).launch_offer(req.model_dump())  # type: ignore[no-any-return]
    except (KeyError, ValueError, RuntimeError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/reset")
def reset(request: Request) -> dict[str, Any]:
    return _sim(request).reset()  # type: ignore[no-any-return]
