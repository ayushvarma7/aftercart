"""Composition root: the service plus the simulator control plane.

This is the only place that wires ``tme`` (service) to ``tme_sim`` (simulator); ``tme`` itself
never imports the simulator.  Run: ``uvicorn tme_server.main:app``.
"""

from __future__ import annotations

import os

from fastapi import FastAPI

from tme.api.app import create_app
from tme.api.service import Service
from tme.config import data_dir
from tme.config_schema import ConfigError
from tme_sim.control import CrowdController


def build_app(db_path: str | None = None) -> FastAPI:
    try:
        svc = Service(db_path or os.environ.get("TME_DB", str(data_dir() / "tme.db")))
    except ConfigError as exc:  # one readable line instead of a traceback
        raise SystemExit(f"configuration error: {exc}") from exc
    svc.sim = CrowdController(svc)
    return create_app(svc)


def __getattr__(name: str) -> FastAPI:
    # lazy `app` so importing this module in tests does not open the production database
    if name == "app":
        return build_app()
    raise AttributeError(name)
