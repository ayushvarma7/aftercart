"""Offline-trained logistic regression P(accept | context, offer). Frozen at serving time."""

from __future__ import annotations

import hashlib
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

    def __init__(
        self, path: str | None = None, dim: int | None = None, schema: str | None = None
    ) -> None:
        super().__init__()
        self.w: Vec | None = None
        self.b = 0.0
        self.trained_on = 0
        self.load_error: str | None = None
        p = Path(path) if path else default_model_path()
        if p.exists():
            try:
                self.load(p, schema, dim)
            except Exception as exc:  # corrupt, tampered or incompatible: serve without it
                self.w = None
                self.load_error = f"{type(exc).__name__}: {exc}"
        else:
            self.load_error = f"model file missing: {p}"

    @staticmethod
    def checksum(w: list[float], b: float) -> str:
        return hashlib.sha256(json.dumps([w, b]).encode()).hexdigest()[:16]

    def load(self, p: Path, schema: str | None = None, dim: int | None = None) -> None:
        d = json.loads(p.read_text())
        w = [float(x) for x in d["w"]]
        if not all(np.isfinite(w)) or not np.isfinite(float(d["b"])):
            raise ValueError("non-finite weights")
        if "checksum" in d and d["checksum"] != self.checksum(w, float(d["b"])):
            raise ValueError("checksum mismatch")
        if schema and d.get("schema") and d["schema"] != schema:
            raise ValueError("feature schema mismatch: retrain with `make train`")
        if dim is not None and len(w) != dim:
            raise ValueError(f"model has {len(w)} weights, features have {dim}")
        self.w = np.asarray(w, dtype=np.float64)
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
        p = np.clip(sigmoid(X @ self.w + self.b), 1e-6, 1 - 1e-6)
        return Scores(p=p, std=np.zeros(len(offers)), p_decision=p)

    def contributions(self, x: Vec) -> Vec | None:
        return None if self.w is None else np.asarray(self.w * x)

    def state_dict(self) -> dict[str, Any]:
        return {"n_updates": 0}
