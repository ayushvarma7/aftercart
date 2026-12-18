"""Gradient-boosted trees with isotonic calibration. Trained offline, frozen at serving time.

The artifact is a joblib file plus a JSON sidecar holding the SHA-256 of that file, the feature
schema hash and the training metrics. The file is only deserialized when the checksum and the
schema both match, so a tampered, truncated or stale model degrades to the next tier instead of
serving wrong scores. (joblib uses pickle: only load artifacts you trained yourself.)
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
from threadpoolctl import threadpool_limits

from tme.config import Offer, data_dir
from tme.policies.base import Policy, Scores, Vec


def default_paths() -> tuple[Path, Path]:
    d = data_dir() / "models"
    return d / "gbm.joblib", d / "gbm.json"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class GbmPolicy(Policy):
    name = "gbm"
    learns = False

    def __init__(
        self, path: str | None = None, dim: int | None = None, schema: str | None = None
    ) -> None:
        super().__init__()
        self.model: Any = None
        self.trained_on = 0
        self.load_error: str | None = None
        blob, meta = (Path(path), Path(path).with_suffix(".json")) if path else default_paths()
        try:
            self.load(blob, meta, schema, dim)
        except Exception as exc:
            self.model = None
            self.load_error = f"{type(exc).__name__}: {exc}"

    def load(self, blob: Path, meta: Path, schema: str | None, dim: int | None) -> None:
        if not blob.exists() or not meta.exists():
            raise FileNotFoundError(f"gbm artifact missing: {blob}")
        m = json.loads(meta.read_text())
        if m["sha256"] != sha256_file(blob):
            raise ValueError("checksum mismatch")
        if schema and m.get("schema") != schema:
            raise ValueError("feature schema mismatch: retrain with `make train-gbm`")
        if dim is not None and int(m["dim"]) != dim:
            raise ValueError("feature dimension mismatch")
        import joblib

        self.model = joblib.load(blob)
        self.score(
            np.zeros((1, int(m["dim"]))), [], np.random.default_rng(0)
        )  # warm up: first call is slow
        self.trained_on = int(m.get("n_train", 0))

    @property
    def ready(self) -> bool:
        return self.model is not None

    def version(self) -> str:
        return f"gbm@n={self.trained_on}"

    def score(self, X: Vec, offers: list[Offer], rng: np.random.Generator) -> Scores:
        if self.model is None:
            raise RuntimeError(f"gbm model unavailable: {self.load_error}")
        # tiny batches: OpenMP thread start-up costs 20x more than the trees (70 ms vs 3 ms)
        with threadpool_limits(limits=1):
            p = np.clip(self.model.predict_proba(X)[:, 1], 1e-6, 1 - 1e-6)
        return Scores(p=p, std=np.zeros(len(p)), p_decision=p)

    def contributions(self, x: Vec) -> Vec | None:
        return None

    def state_dict(self) -> dict[str, Any]:
        return {"n_updates": 0}
