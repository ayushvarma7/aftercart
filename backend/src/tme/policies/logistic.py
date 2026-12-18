"""Offline-trained logistic regression P(accept | context, offer). Frozen at serving time."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from tme.config import Offer, data_dir
from tme.policies.base import Policy, Scores, Vec


def sigmoid(z: Vec) -> Vec:
    return np.asarray(1.0 / (1.0 + np.exp(-np.clip(z, -30, 30))))


def default_model_path() -> Path:
    return data_dir() / "models" / "lr.json"


class LogisticPolicy(Policy):
    name = "logistic"
    learns = False

    def __init__(self, path: str | None = None, dim: int | None = None) -> None:
        super().__init__()
        self.w: Vec | None = None
        self.b = 0.0
        self.trained_on = 0
        p = Path(path) if path else default_model_path()
        if p.exists():
            self.load(p)
        elif dim is not None:
            self.w = np.zeros(dim)

    def load(self, p: Path) -> None:
        d = json.loads(p.read_text())
        self.w = np.asarray(d["w"], dtype=np.float64)
        self.b = float(d["b"])
        self.trained_on = int(d.get("n_train", 0))

    @property
    def ready(self) -> bool:
        return self.w is not None

    def version(self) -> str:
        return f"logistic@n={self.trained_on}"

    def score(self, X: Vec, offers: list[Offer], rng: np.random.Generator) -> Scores:
        if self.w is None:
            raise RuntimeError("logistic model not trained: run `make train`")
        p = sigmoid(X @ self.w + self.b)
        return Scores(p=p, std=np.zeros(len(offers)), p_decision=p)

    def contributions(self, x: Vec) -> Vec | None:
        return None if self.w is None else np.asarray(self.w * x)

    def state_dict(self) -> dict[str, Any]:
        return {"n_updates": 0}
