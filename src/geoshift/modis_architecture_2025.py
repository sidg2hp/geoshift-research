"""Offline learner sensitivity on the opened 2025 HRRR comparison only."""
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment
from threadpoolctl import threadpool_limits

from . import modis_architecture as arch
from . import modis_pivot_2025_diagnosis as diagnosis

trial, p = diagnosis.trial, diagnosis.p
OUT = trial.SCORE / "architectures-v1"
PLAN = p.ROOT / "docs/ARCHITECTURE_2025_PLAN.md"
ARMS = ("anchor", "recipient_only", "shuffle", "aligned")


def extrema(own, cross, truth, allowed):
    """Keep unobserved recipients as permutation nodes, even in the observed-only loss."""
    observed = np.isfinite(truth)
    if not observed.any():
        raise ValueError("empty state")
    y = np.nan_to_num(truth)
    loss = np.abs(y-own)[:, None] - np.abs(y[:, None]-cross)
    loss[~observed] = 0
    radius = np.abs(own[:, None]-cross)
    radius[observed] = 0

    def optimize(cost, sign):
        ij = linear_sum_assignment(np.where(allowed, sign*cost, np.inf))
        return cost[ij].sum()

    return [optimize(loss, 1)/observed.sum(), optimize(loss, -1)/observed.sum(),
            optimize(loss-radius, 1)/len(y), optimize(loss+radius, -1)/len(y)]


def paired(errors):
    """Use identical recipient indices for all arms and learners."""
    rng = np.random.default_rng(731)
    draws, state_means = [], []
    for state in sorted(errors):
        x = errors[state]  # recipients, learners, arms
        state_means.append(x.mean(axis=0))
        indices = rng.integers(len(x), size=(2000, len(x)))
        draws.append(x[indices].mean(axis=1))
    return np.array(state_means), np.mean(draws, axis=0)


def evaluate(factory, rows, source, matched, groups, wx, donors, labels, reference=None):
    def features(i, j):
        return [rows[i]["level"], *wx[i], *rows[i]["quality"], *rows[j]["image"]]

    def design(i, arm):
        if arm == "anchor":
            return wx[i]
        if arm == "recipient_only":
            return [rows[i]["level"], *wx[i], *rows[i]["quality"]]
        return features(i, donors[i] if arm == "shuffle" else i)

    fits = {}
    for arm in ARMS:
        ids = source if arm == "anchor" else matched
        fits[arm] = factory().fit([design(i, arm) for i in ids],
                                  [rows[i]["yield"]-rows[i]["level"] for i in ids])
    errors, ranges = {}, []
    for state, ids in groups.items():
        levels = np.array([rows[i]["level"] for i in ids])
        pred = np.column_stack([levels+fits[a].predict([design(i, a) for i in ids]) for a in ARMS])
        if reference is not None:
            np.testing.assert_allclose(pred, [[reference[i][a] for a in ARMS] for i in ids],
                                       atol=1e-8, rtol=0)
        y = np.array([labels[i]["yield"] if labels.get(i, {}).get("status") == "observed"
                      else np.nan for i in ids])
        mask = np.isfinite(y)
        errors[state] = np.abs(pred[mask] - y[mask, None])
        n = len(ids)
        cross = levels[:, None] + fits["shuffle"].predict(
            [features(i, j) for i in ids for j in ids]).reshape(n, n)
        points = [rows[i]["geo"].representative_point() for i in ids]
        q = np.array([rows[i]["quality"][0] for i in ids])
        dist = np.array([[a.distance(b) for b in points] for a in points])
        allowed = ((dist >= 50000) & (dist <= 250000) &
                   (np.abs(q[:, None]-q) <= .15) & (np.abs(levels[:, None]-levels) <= 35))
        edges = np.arange(n), [ids.index(donors[i]) for i in ids]
        if not allowed[edges].all():
            raise ValueError("infeasible locked donor")
        np.testing.assert_allclose(cross[edges], pred[:, 2], atol=1e-8, rtol=0)
        ranges.append(extrema(pred[:, 3], cross, y, allowed))
    return errors, np.mean(ranges, axis=0).tolist()


def run():
    lock, original, outcome, files = diagnosis.verify()
    source, target, locks = trial.gate()
    wx, rows, training, held, _, _ = trial.load_features(source, target, locks)
    donors = {**locks["source"]["donors"], **locks["target"]["donors"]}
    ids = [r["id"] for r in training]
    matched = [i for i in ids if i in locks["source"]["source_training"]]
    reference = lock["predictions"]["operational"]
    expected = {"2025:"+k for k in target}
    if (set(reference) != expected or sorted(ids) != lock["source_rows"] or
            sorted(matched) != lock["matched_source_rows"] or len(matched) != 165 or len(ids) != 196
            or any(i[5:7] in p.RESERVED for i in expected | set(ids))):
        raise ValueError("cohort mismatch")
    groups = {s: sorted(r["id"] for r in held if r["state"] == s and r["id"] in donors)
              for s in sorted(p.TARGET_STATES.values())}
    labels = p.read(outcome)["outcomes"]
    nodes = {i for group in groups.values() for i in group}
    if (not labels.keys() <= expected or nodes != {i for i in expected if reference[i]["matched"]}
            or len(nodes) != 72 or sum(labels.get(i, {}).get("status") == "observed" for i in nodes) != 58):
        raise ValueError("outcome or match roster mismatch")
    paths = [PLAN, Path(__file__), Path(arch.__file__), Path(diagnosis.__file__), outcome, *files]
    p.freeze(OUT/"plan.json", {str(f.relative_to(p.ROOT)): p.digest(f) for f in paths})
    errors, results = [], {}
    for name, factory in arch.learners().items():
        loss, bounds = evaluate(factory, rows, ids, matched, groups, wx["operational"], donors,
                                labels, reference if name == "ridge" else None)
        errors.append(loss)
        results[name] = dict(target_bounds=bounds[:2], joint_bounds=bounds[2:])
    states, draws = paired({s: np.stack([e[s] for e in errors], axis=1) for s in groups})
    for index, (name, result) in enumerate(results.items()):
        result["mae"] = dict(zip(ARMS, states[:, index].mean(0).tolist()))
        result["states"] = {s: dict(zip(ARMS, values.tolist()))
                            for s, values in zip(groups, states[:, index])}
        for arm in ("shuffle", "recipient_only", "donor_change_vs_ridge"):
            j = 1 if arm == "recipient_only" else 2
            gap = states[:, index, 3] - states[:, index, j]
            sample = draws[:, index, 3] - draws[:, index, j]
            if arm == "donor_change_vs_ridge":
                gap -= states[:, 0, 3] - states[:, 0, 2]
                sample -= draws[:, 0, 3] - draws[:, 0, 2]
            result[arm] = dict(penalty=float(gap.mean()), interval=np.quantile(sample, [.025,.975]).tolist(),
                               positive_states=int((gap > 0).sum()))
        if name == "ridge":
            for arm, ci in original["operational"]["conditional_intervals"].items():
                np.testing.assert_allclose(result[arm]["interval"], -np.array(ci[::-1]), atol=1e-9)
        print(name, {k:v for k,v in result.items() if k != "states"})
    p.freeze(OUT/"summary.json", results)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()
