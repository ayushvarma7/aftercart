"""Validate our IPS/SNIPS/DR on the Open Bandit Dataset sample shipped with `obp`.

Needs the optional `obp` install (see requirements-ope.txt); run it in its own venv:
  PYTHONPATH=src python scripts/ope_obd.py --campaign men --out ../reports/ope.json

Logged data: uniform-random policy. Target: Bernoulli Thompson Sampling (obp's BernoulliTS with
the ZOZOTOWN prior). Ground truth: the on-policy click-through rate of BTS in the BTS logs, which
the dataset records for the same campaign. Open Bandit Dataset: ZOZO, Inc., CC BY 4.0.
obp is Apache-2.0. The sample is small (about 10k rows per policy), so CIs are wide.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from obp.dataset import OpenBanditDataset
from obp.ope import (
    DoublyRobust,
    InverseProbabilityWeighting,
    OffPolicyEvaluation,
    RegressionModel,
    SelfNormalizedInverseProbabilityWeighting,
)
from obp.policy import BernoulliTS
from sklearn.linear_model import LogisticRegression

from tme.measurement.ope import effective_sample_size, estimate_all

# obp 0.4.1 predates pandas 2 and calls DataFrame.drop(label, axis) positionally; shim that.
_drop = pd.DataFrame.drop


def _drop_compat(self, *args, **kw):  # type: ignore[no-untyped-def]
    if len(args) == 2:
        kw["axis"], args = args[1], args[:1]
    return _drop(self, *args, **kw)


pd.DataFrame.drop = _drop_compat  # type: ignore[method-assign]
_concat = pd.concat


def _concat_compat(objs, *args, **kw):  # type: ignore[no-untyped-def]
    if args:
        kw["axis"] = args[0]
    return _concat(objs, **kw)


pd.concat = _concat_compat  # type: ignore[assignment]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--campaign", default="men")
    ap.add_argument("--seed", type=int, default=12345)
    ap.add_argument("--out", default="../reports/ope.json")
    a = ap.parse_args()

    ds = OpenBanditDataset(behavior_policy="random", campaign=a.campaign)
    fb = ds.obtain_batch_bandit_feedback()
    n = fb["n_rounds"]
    pol = BernoulliTS(
        n_actions=ds.n_actions,
        len_list=ds.len_list,
        is_zozotown_prior=True,
        campaign=a.campaign,
        random_state=a.seed,
    )
    dist = pol.compute_batch_action_dist(n_rounds=n, n_sim=100000)  # (n, n_actions, len_list)
    ar = np.arange(n)
    act, pos, r, pb = fb["action"], fb["position"], fb["reward"].astype(float), fb["pscore"]
    w = dist[ar, act, pos] / pb

    reg = RegressionModel(
        n_actions=ds.n_actions,
        len_list=ds.len_list,
        action_context=fb["action_context"],
        base_model=LogisticRegression(C=100, max_iter=2000, random_state=a.seed),
    )
    q = reg.fit_predict(
        context=fb["context"], action=act, reward=r, position=pos, random_state=a.seed
    )  # (n, n_actions, len_list)
    q_log = q[ar, act, pos]
    q_tgt = np.einsum("nap,nap->np", dist, q)[ar, pos]

    est = estimate_all(r, w, q_log, q_tgt, n_boot=500, seed=a.seed)
    ref = OffPolicyEvaluation(
        bandit_feedback=fb,
        ope_estimators=[
            InverseProbabilityWeighting(),
            SelfNormalizedInverseProbabilityWeighting(),
            DoublyRobust(),
        ],
    ).estimate_policy_values(action_dist=dist, estimated_rewards_by_reg_model=q)
    ref = {k: float(v) for k, v in ref.items()}
    for ours, theirs in (("ips", "ipw"), ("snips", "snipw"), ("dr", "dr")):
        assert abs(est[ours]["mean"] - ref[theirs]) < 1e-6, (ours, est[ours]["mean"], ref[theirs])
    truth = OpenBanditDataset.calc_on_policy_policy_value_estimate(
        behavior_policy="bts", campaign=a.campaign
    )
    out_path = Path(a.out)
    prev = json.loads(out_path.read_text()) if out_path.exists() else {}
    prev["obd"] = {
        "campaign": a.campaign,
        "n_logged": int(n),
        "target": "BernoulliTS (ZOZOTOWN prior)",
        "truth_on_policy_ctr": float(truth),
        "random_policy_ctr": float(r.mean()),
        "estimates": est,
        "obp_reference": ref,
        "ess": effective_sample_size(w),
        "note": "sample data only; truth is the BTS policy's own logged CTR",
        "license": "Open Bandit Dataset CC BY 4.0 (ZOZO, Inc.); obp Apache-2.0",
    }
    out_path.write_text(json.dumps(prev, indent=2))
    print("truth", round(float(truth), 5), "random", round(float(r.mean()), 5))
    for k, v in est.items():
        print(k, {x: round(y, 5) for x, y in v.items()})


if __name__ == "__main__":
    main()
