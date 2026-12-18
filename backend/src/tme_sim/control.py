"""Simulator control interface used by the API's /v1/sim routes (wired in tme_server)."""

from __future__ import annotations

import dataclasses
import threading
import time
import uuid
from typing import Any

import numpy as np
import pandas as pd

from tme.api.service import Service
from tme.policies.registry import build_policies
from tme_sim.hidden_rule import HiddenRule
from tme_sim.runner import CrowdRunner, load_crowd


class CrowdController:
    def __init__(self, service: Service, seed: int = 101) -> None:
        self.svc = service
        self.rule = HiddenRule("rule_v1")
        self.seed = seed
        self.jobs: dict[str, dict[str, Any]] = {}
        self._contexts: pd.DataFrame | None = None
        self.cursor = 0
        self._lock = threading.Lock()
        self._n_launched = 0

    # ---- contexts
    def contexts(self) -> pd.DataFrame:
        if self._contexts is None:
            self._contexts = load_crowd()
        return self._contexts

    def _take(self, n: int) -> pd.DataFrame:
        df = self.contexts()
        with self._lock:
            idx = (np.arange(n) + self.cursor) % len(df)
            self.cursor = int((self.cursor + n) % len(df))
        return df.iloc[idx].reset_index(drop=True)

    # ---- API
    def status(self) -> dict[str, Any]:
        running = [j for j in self.jobs.values() if j["status"] == "running"]
        return {
            "available": True,
            "rule_version": self.rule.version,
            "cursor": self.cursor,
            "running_jobs": len(running),
            "new_offers": sorted(self.rule.offer_lift),
        }

    def job(self, job_id: str) -> dict[str, Any] | None:
        return self.jobs.get(job_id)

    def start_crowd(self, n: int, policy: str, rule_version: str | None) -> dict[str, Any]:
        if rule_version:
            self.rule.set_version(rule_version)
        job_id = f"job_{uuid.uuid4().hex[:8]}"
        job = {
            "job_id": job_id,
            "status": "running",
            "done": 0,
            "total": n,
            "policy": policy,
            "message": "",
        }
        self.jobs[job_id] = job
        block = self._take(n)
        t = threading.Thread(target=self._run, args=(job, block, policy), daemon=True)
        t.start()
        return job

    def _run(self, job: dict[str, Any], block: pd.DataFrame, policy: str) -> None:
        svc = self.svc
        # the crowd shares the live engine, so web shoppers and crowd teach the same models
        runner = CrowdRunner(
            svc.engine, self.rule, seed=self.seed + self._n_launched + len(self.jobs)
        )
        runner.set_truth_sink(self._write_truth)
        try:
            for i, row in enumerate(block.itertuples()):
                runner.step(row, policy)
                job["done"] = i + 1
            job["status"] = "done"
        except Exception as exc:  # surface to the UI instead of dying silently
            job["status"] = "error"
            job["message"] = str(exc)
        finally:
            svc.checkpoint_all()

    def _write_truth(self, row: dict[str, Any]) -> None:
        self.svc.db.exec(
            "INSERT OR REPLACE INTO sim_truth(decision_id, p_true, oracle_ev, chosen_true_ev, rule_version)"
            " VALUES(?,?,?,?,?)",
            (
                row["decision_id"],
                row["p_true"],
                row["oracle_ev"],
                row["chosen_true_ev"],
                row["rule_version"],
            ),
        )

    def set_rule(self, rule_version: str) -> dict[str, Any]:
        self.rule.set_version(rule_version)
        n = self.svc.db.one("SELECT COUNT(*) AS n FROM decisions WHERE source='crowd'")
        self.svc.sink.event(
            "drift", {"rule_version": rule_version, "after_decisions": n["n"] if n else 0}
        )
        return {"rule_version": rule_version}

    def launch_offer(self, req: dict[str, Any]) -> dict[str, Any]:
        svc = self.svc
        tpl = svc.engine.offers.get(req["template_offer_id"])
        if tpl is None:
            raise KeyError(f"unknown template offer {req['template_offer_id']}")
        self._n_launched += 1
        oid = f"new_{self._n_launched}_{uuid.uuid4().hex[:4]}"
        offer = dataclasses.replace(
            tpl,
            id=oid,
            title=req["title"],
            payout=float(req["payout"]),
            category=req.get("category") or tpl.category,
            launched_at=0.0,
        )
        svc.launch_offer(offer)
        # the new offer is genuinely appealing (+0.9 logit) so a good learner should surface it
        self.rule.offer_lift[oid] = 0.9
        n = svc.db.one("SELECT COUNT(*) AS n FROM decisions WHERE source='crowd'")
        svc.sink.event(
            "cold_start",
            {"offer_id": oid, "title": offer.title, "after_decisions": n["n"] if n else 0},
        )
        return {"offer_id": oid, "title": offer.title, "launched_at": time.time()}

    def reset(self) -> dict[str, Any]:
        svc = self.svc
        db = svc.db
        db.execmany(
            [
                (
                    "DELETE FROM feedback WHERE decision_id IN (SELECT decision_id FROM decisions WHERE source='crowd')",
                    (),
                ),
                ("DELETE FROM sim_truth", ()),
                (
                    "DELETE FROM exposures WHERE shopper_id NOT IN (SELECT shopper_id FROM shoppers)",
                    (),
                ),
                ("DELETE FROM orders WHERE source='crowd'", ()),
                ("DELETE FROM decisions WHERE source='crowd'", ()),
                ("DELETE FROM events", ()),
                ("DELETE FROM model_state", ()),
            ]
        )
        demo = {r["shopper_id"] for r in db.query("SELECT shopper_id FROM shoppers")}
        for sid in svc.engine.state.shopper_ids() - demo:
            svc.engine.state.reset(sid)
        fresh = build_policies(svc.world, svc.engine.features.dim, svc.engine.features.schema_hash)
        for name, p in fresh.items():
            p.name = name
            svc.engine.policies[name] = p
        self.rule.set_version("rule_v1")
        self.cursor = 0
        self.jobs.clear()
        return {"reset": True}
