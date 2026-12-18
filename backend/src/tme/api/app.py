"""FastAPI application factory."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from tme.api import routes_decide, routes_metrics, routes_partner, routes_shoppers, routes_sim
from tme.api.service import Service
from tme.config import data_dir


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
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )
    app.state.service = svc
    for r in (
        routes_decide.router,
        routes_shoppers.router,
        routes_metrics.router,
        routes_sim.router,
        routes_partner.router,
    ):
        app.include_router(r)
    return app
