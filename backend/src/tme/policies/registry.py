"""Config-driven policy registry: policies.yaml maps a name to ``module:Class`` + params."""

from __future__ import annotations

import importlib
from typing import Any

from tme.config import World
from tme.policies.base import Policy


def build_policy(cls_path: str, params: dict[str, Any]) -> Policy:
    module, _, cls = cls_path.partition(":")
    klass = getattr(importlib.import_module(module), cls)
    policy: Policy = klass(**params)
    return policy


def build_policies(world: World, dim: int, schema: str | None = None) -> dict[str, Policy]:
    out: dict[str, Policy] = {}
    for name, cfg in world.policies.items():
        params = dict(cfg.params)
        if cfg.cls.endswith(("LinTSPolicy", "EpsilonGreedyPolicy", "LogisticPolicy")):
            params["dim"] = dim
        if cfg.cls.endswith(("LogisticPolicy", "GbmPolicy")):
            params["schema"] = schema
        p = build_policy(cfg.cls, params)
        p.name = name
        out[name] = p
    return out
