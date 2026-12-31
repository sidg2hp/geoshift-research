"""Run an outcome-blind partial permutation on the scored development folds."""
from collections import defaultdict
import json
from pathlib import Path
import statistics

from . import modis_attrition_evaluation as attr
from . import modis_extended_evaluation as base
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-partial-placebo-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_PARTIAL_PLACEBO.md"


def assignments(rows, rng):
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    groups = defaultdict(list)
    for row in rows:
        if row["image"] is not None:
            groups[row["state"], row["year"]].append(row)
    result = {}
    for _, group in sorted(groups.items()):
        n = len(group)
        cost = np.full((n, n), np.inf)
        for i, a in enumerate(group):
            for j, b in enumerate(group):
                d = a["point"].distance(b["point"])
                quality = abs(a["quality"][0] - b["quality"][0])
                if i != j and d >= 50_000 and quality <= .15:
                    jitter = 0 if rng is None else rng.uniform(0, 150_000)
                    cost[i, j] = d + 100_000 * quality + jitter
        finite = cost[np.isfinite(cost)]
        penalty = (n + 1) * (1 + (float(finite.max()) if finite.size else 0))
        np.fill_diagonal(cost, penalty)
        lhs, rhs = linear_sum_assignment(cost)
        for i, j in zip(lhs, rhs):
            if i != j:
                result[group[i]["id"]] = group[j]
    return result


def learner(name):
    if name == "ridge":
        from sklearn.linear_model import Ridge
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        return make_pipeline(StandardScaler(), Ridge(alpha=10))
    from catboost import CatBoostRegressor
    return CatBoostRegressor(loss_function="MAE", iterations=300, depth=4, learning_rate=.04,
                             random_seed=731, thread_count=1, verbose=False, allow_writing_files=False)


def run_fold(train, test, stored, model, rng):
    source = assignments(train, rng)
    target = assignments(test, rng)
    y = [r["yield"] for r in test]
    ids = [r["id"] for r in test]
    if ({r["id"]: r["yield"] for r in test} != stored["truth"]
            or any(r["id"] in target and r["id"] not in stored["predictions"]["weather"] for r in test)):
        raise ValueError("frozen forward fold changed")
    weather = stored["predictions"]["weather"]
    selected_train = [r for r in train if r["id"] in source]
    selected_test = [r for r in test if r["id"] in target]

    def predict(swap):
        estimator = learner(model)

        def features(row, donor):
            image = donor[row["id"]]["image"] if swap else row["image"]
            return row["base"] + row["quality"] + image

        estimator.fit([features(r, source) for r in selected_train], [r["yield"] for r in selected_train])
        output = dict(weather)
        if selected_test:
            predictions = estimator.predict([features(r, target) for r in selected_test])
            output.update(zip((r["id"] for r in selected_test), map(float, predictions)))
        return output

    if len(selected_train) < 40:
        raise ValueError("too few matched source rows")
    forecast = {"weather": weather, "fusion": predict(False), "shuffle": predict(True)}
    mae = {arm: statistics.mean(abs(outcome - p[key]) for outcome, key in zip(y, ids))
           for arm, p in forecast.items()}
    return {"mae": mae, "source_matched": len(source), "target_matched": len(target), "target": len(test),
            "source_donors": {k: r["id"] for k, r in source.items()},
            "target_donors": {k: r["id"] for k, r in target.items()},
            "predictions": forecast}


def main():
    import numpy as np

    keys, weather, observations, _ = attr.setup()
    _, geo = base.boundaries(set(keys))
    prior = attr.OUT / "predictions.json"
    outcomes_path = attr.OUT / "outcomes.json"
    previous = json.loads(prior.read_bytes())
    labels = json.loads(outcomes_path.read_bytes())["outcomes"]
    rows, _ = base.prior.load_rows(labels, observations, weather, geo)
    contract = {p.name: base.prior.digest(p) for p in (PLAN, Path(__file__), prior, outcomes_path)}
    contract["attrition_protocol"] = base.prior.digest(attr.PLAN)
    marker = OUT / "registration.json"
    if not marker.exists():
        write_private_json(marker, contract)
    if json.loads(marker.read_bytes()) != contract:
        raise ValueError("partial matching sensitivity changed")
    folds = {s: attr.partitions(rows, geo, s, True) for s in sorted(base.STATES)}
    specs = [("ridge", None), ("catboost", None), *(("ridge", i) for i in range(731, 739))]
    summary, detailed = {}, {}
    for name, seed in specs:
        model_id = f"{name}:{seed if seed is not None else 'distance'}"
        rng = None if seed is None else np.random.default_rng(seed)
        reports = {s: run_fold(train, test, previous[f"forward_state:{name}"][s], name, rng)
                   for s, (train, test) in folds.items()}
        detailed[model_id] = reports
        summary[model_id] = {"macro": {arm: statistics.mean(r["mae"][arm] for r in reports.values())
                                      for arm in ("weather", "fusion", "shuffle")},
                             "states": {s: {k: v for k, v in r.items()
                                            if k not in ("predictions", "source_donors", "target_donors")}
                                        for s, r in reports.items()}}
    write_private_json(OUT / "results.json", summary)
    write_private_json(OUT / "predictions.json", detailed)
    print(json.dumps({key: item["macro"] for key, item in summary.items()}, sort_keys=True))


if __name__ == "__main__":
    main()
