"""FastAPI application factory."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from tme.api import routes_decide, routes_metrics, routes_partner, routes_shoppers, routes_sim
from tme.api.hardening import METRICS, Hardening, cors_origin_regex, limits_from_env
from tme.api.service import Service
from tme.config import data_dir, repo_root


def create_app(service: Service | None = None, db_path: str | None = None) -> FastAPI:
    path = db_path or os.environ.get("TME_DB", str(data_dir() / "tme.db"))
    svc = service or Service(path)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        svc.checkpoint_all()

    app = FastAPI(
        title="Transaction Moment Engine",
        version="0.1.0",
        description="Fictional real-time post-purchase offer decisioning. Not affiliated with any company.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=cors_origin_regex(),
        allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
        allow_headers=["content-type", "x-request-id"],
        expose_headers=["x-request-id", "retry-after"],
    )
    ip_limit, shopper_limit = limits_from_env()
    app.add_middleware(Hardening, ip_limit=ip_limit, shopper_limit=shopper_limit)
    app.state.service = svc
    app.state.shopper_limit = shopper_limit

    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        """Liveness: the process is up and serving."""
        return {"status": "ok"}

    @app.get("/readyz", include_in_schema=False)
    def readyz() -> JSONResponse:
        """Readiness: database reachable and at least one scoring policy usable."""
        checks = svc.readiness()
        return JSONResponse(checks, status_code=200 if checks["ready"] else 503)

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> PlainTextResponse:
        METRICS.inc("tme_scrapes_total")
        return PlainTextResponse(svc.prometheus() + METRICS.render())

    @app.get("/sdk/tme.js", include_in_schema=False)
    def sdk() -> FileResponse:
        f = repo_root() / "sdk" / "tme.js"
        if not f.exists():
            raise HTTPException(404, "sdk not found")
        return FileResponse(
            f, media_type="application/javascript", headers={"Cache-Control": "no-cache"}
        )

    for r in (
        routes_decide.router,
        routes_shoppers.router,
        routes_metrics.router,
        routes_sim.router,
        routes_partner.router,
    ):
        app.include_router(r)
    return app
