from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from tme.api import schemas as S
from tme.api.service import Service

router = APIRouter(prefix="/v1", tags=["decide"])


def svc(request: Request) -> Service:
    s: Service = request.app.state.service
    return s


def per_shopper_limit(request: Request, shopper_id: str) -> None:
    lim = request.app.state.shopper_limit
    if lim is None:
        return
    wait = lim.take(shopper_id)
    if wait > 0:
        raise HTTPException(
            429, "too many requests for this shopper", headers={"Retry-After": str(int(wait) + 1)}
        )


@router.post("/decide", response_model=S.DecideResponse)
def decide(req: S.DecideRequest, request: Request) -> S.DecideResponse:
    per_shopper_limit(request, req.shopper_id)
    try:
        return svc(request).decide(req)
    except KeyError as exc:
        raise HTTPException(404, f"unknown shopper {exc.args[0]}") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/whatif", response_model=S.DecideResponse)
def whatif(req: S.DecideRequest, request: Request) -> S.DecideResponse:
    """Dry-run decide: same scoring, nothing is logged, learned or counted against caps."""
    try:
        return svc(request).decide(req, commit=False)
    except KeyError as exc:
        raise HTTPException(404, f"unknown shopper {exc.args[0]}") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/feedback", response_model=S.FeedbackResponse)
def feedback(req: S.FeedbackRequest, request: Request) -> S.FeedbackResponse:
    s = svc(request)
    try:
        resp = s.feedback(req)
    except KeyError as exc:
        raise HTTPException(404, f"unknown decision {exc.args[0]}") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return resp


@router.get("/policies")
def policies(request: Request) -> list[dict[str, object]]:
    s = svc(request)
    return [
        {"name": n, "version": p.version(), "learns": p.learns, "n_updates": p.n_updates}
        for n, p in s.engine.policies.items()
    ]


@router.get("/flags")
def get_flags(request: Request) -> dict[str, object]:
    return svc(request).world.flags.as_dict()


@router.put("/flags")
def put_flags(upd: S.FlagsUpdate, request: Request) -> dict[str, object]:
    fl = svc(request).world.flags
    for k, v in upd.model_dump(exclude_none=True).items():
        setattr(fl, k, v)
    return fl.as_dict()


@router.get("/sessions/{session_id}")
def session_funnel(session_id: str, request: Request) -> dict[str, object]:
    """The decisions made so far in one checkout session, in order (the funnel view)."""
    s = svc(request)
    sess = s.engine.sessions.peek(session_id)
    if sess is None:
        raise HTTPException(404, "unknown session")
    return {
        "session_id": sess.session_id,
        "order_id": sess.order_id,
        "retailer_id": sess.retailer_id,
        "decisions": [
            {
                "decision_id": d.decision_id,
                "placement": d.placement,
                "offer_id": d.offer_id,
                "title": s.engine.offers[d.offer_id].title if d.offer_id else None,
                "outcome": d.outcome,
            }
            for d in sess.decisions
        ],
    }
