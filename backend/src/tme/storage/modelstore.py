"""Checkpoint policy state to SQLite as an npz blob (no pickle)."""

from __future__ import annotations

import io
import json
import time
from typing import Any

import numpy as np

from tme.policies.base import Policy
from tme.storage.db import Database


def encode_state(state: dict[str, Any]) -> bytes:
    arrays = {k: v for k, v in state.items() if isinstance(v, np.ndarray)}
    plain = {k: v for k, v in state.items() if not isinstance(v, np.ndarray)}
    buf = io.BytesIO()
    payload: dict[str, Any] = {
        "__json__": np.frombuffer(json.dumps(plain).encode(), dtype=np.uint8)
    }
    payload.update(arrays)
    np.savez_compressed(buf, **payload)
    return buf.getvalue()


def decode_state(blob: bytes) -> dict[str, Any]:
    with np.load(io.BytesIO(blob), allow_pickle=False) as z:
        out: dict[str, Any] = json.loads(bytes(z["__json__"]).decode())
        for k in z.files:
            if k != "__json__":
                out[k] = z[k]
    return out


def save_policy(db: Database, policy: Policy) -> None:
    with policy.lock:
        state = policy.state_dict()
        version = policy.version()
        n = policy.n_updates
    db.exec(
        "INSERT INTO model_state(policy, version, blob, n_updates, updated_at) VALUES(?,?,?,?,?)"
        " ON CONFLICT(policy) DO UPDATE SET version=excluded.version, blob=excluded.blob,"
        " n_updates=excluded.n_updates, updated_at=excluded.updated_at",
        (policy.name, version, encode_state(state), n, time.time()),
    )


def load_policy(db: Database, policy: Policy) -> bool:
    row = db.one("SELECT blob FROM model_state WHERE policy=?", (policy.name,))
    if not row:
        return False
    with policy.lock:
        policy.load_state_dict(decode_state(row["blob"]))
    return True
