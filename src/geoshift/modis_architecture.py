"""Offline 2024 development sensitivity. Never run a target-season acquisition."""
import json
from pathlib import Path
from unittest.mock import patch

from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.kernel_ridge import KernelRidge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from . import modis_pivot_replay as replay

p = replay.p
OUT = replay.OUT / "architectures-v1"
PLAN = p.ROOT / "docs/ARCHITECTURE_2024_PLAN.md"


def learners():
    return {
        "ridge": replay.expert.ridge,
        "rbf": lambda: make_pipeline(StandardScaler(), KernelRidge(kernel="rbf", alpha=1)),
        "extra_trees": lambda: ExtraTreesRegressor(n_estimators=300, min_samples_leaf=5,
                                                   random_state=731, n_jobs=1),
        "boosting": lambda: HistGradientBoostingRegressor(
            max_iter=100, learning_rate=.05, max_leaf_nodes=7, min_samples_leaf=10,
            l2_regularization=1, early_stopping=False, random_state=731),
    }


def summary(result):
    if result["status"] != "exploratory_2024_replay":
        raise ValueError("support gate failed")
    groups = [r["matched_only"] for r in result["states"].values() if r["matched"]]
    scores = result["matched_only"]
    contrasts = {}
    for arm, (low, high) in result["matched_gain_intervals"].items():
        contrasts[arm] = dict(penalty=scores["aligned"]-scores[arm], interval=[-high, -low],
                              losses=sum(r["aligned"] > r[arm] for r in groups))
    return dict(mae=scores, contrasts=contrasts, states=len(groups),
                observed=sum(r["matched"] for r in result["states"].values()))


def main():
    source, target = p.register()
    baseline = replay.OUT / "forecast-lock.json"
    original = p.read(baseline)
    if any(p.digest(p.ROOT / k) != h for k,h in original["files"].items()):
        raise ValueError("replay provenance changed")
    results = {}
    p.freeze(OUT / "plan.json", dict(plan=p.digest(PLAN), script=p.digest(Path(__file__)),
                                    prior=p.digest(baseline)))
    for name, factory in learners().items():
        folder = OUT / name
        # Keep the pinned replay module byte-identical. Redirect every new lock.
        with patch.object(replay, "OUT", folder), patch.object(replay.expert, "ridge", factory):
            predictions = replay.predict(source, target)
        lock = p.read(folder / "forecast-lock.json")
        if any(lock[k] != original[k] for k in ("matched_source_rows", "source_rows")):
            raise ValueError("training cohort changed")
        if name == "ridge" and lock != original:
            raise ValueError("Ridge replay differs")
        if set(predictions) != {"2024:"+k for k in target}:
            raise ValueError("unexpected replay year or roster")
        outcome = replay.replay_score(predictions)
        if name == "ridge" and outcome != p.read(replay.OUT / "results.json"):
            raise ValueError("baseline scores differ")
        p.freeze(folder / "results.json", outcome)
        results[name] = summary(outcome)
    p.freeze(OUT / "summary.json", results)
    print(json.dumps(results))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
