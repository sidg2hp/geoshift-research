"""Nested, retrospective comparison of gain routing and direct multi-expert deferral."""
import json
import math
from pathlib import Path
import statistics

from . import modis_attrition_evaluation as attr
from . import modis_extended_evaluation as base
from .modis_partial_placebo import OUT as PLACEBO, learner
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-dated-routing-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_ROUTING_DIAGNOSTIC.md"
POLICIES = ("weather", "always_fuse", "disagreement", "quality_gain", "full_gain", "mao", "oracle")


def experts(source, test):
    if len(source) < 40 or len({r["state"] for r in source}) < 3:
        raise ValueError("insufficient inner geographic training support")
    eligible = [r for r in source if r["image"] is not None]
    if len(eligible) < 30:
        raise ValueError("insufficient inner image training support")
    models = {}
    base_features = lambda r: r["base"]
    image_features = lambda r: r["base"] + r["quality"] + r["image"]
    for name, cohort, features in (("weather", source, base_features), ("fusion", eligible, image_features)):
        fit = learner("catboost")
        fit.fit([features(r) for r in cohort], [r["yield"] for r in cohort])
        models[name] = list(map(float, fit.predict([features(r) for r in test]))) if test else []
    return list(zip(test, models["weather"], models["fusion"]))


def paired_inner(outer_train, geo):
    states = sorted({row["state"] for row in outer_train})
    result = []
    for state in states:
        polygon = [g for k, g in geo.items() if base.prior.STATES[k[:2]] == state]
        source = [r for r in outer_train if r["state"] != state
                  and all(r["geo"].distance(footprint) >= 40_000 for footprint in polygon)]
        test = [r for r in outer_train if r["state"] == state and r["image"] is not None]
        result.extend(experts(source, test))
    if len(result) != sum(r["image"] is not None for r in outer_train):
        raise ValueError("inner source rows not scored exactly once")
    return result


def x_quality(r, a, b):
    return r["base"][:2] + r["quality"]


def x_full(r, a, b):
    return r["base"] + r["quality"] + r["image"] + [a, b, b-a, abs(b-a)]


def route(source, target, outside):
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    import numpy as np

    ids = [r["id"] for r in target]
    y = {r["id"]: r["yield"] for r in target}
    if y != outside["truth"]:
        raise ValueError("outer frozen target changed")
    a, b = (outside["predictions"][key] for key in ("weather", "fusion"))
    tested = [(r, a[r["id"]], b[r["id"]]) for r in target if r["image"] is not None]
    keys = [r["id"] for r, _, _ in tested]
    if any(a[r["id"]] != b[r["id"]] for r in target if r["image"] is None):
        raise ValueError("experts violate weather fallback")
    error_a = np.array([abs(r["yield"]-u) for r, u, _ in source])
    error_b = np.array([abs(r["yield"]-v) for r, _, v in source])
    policies = {"weather": set(), "always_fuse": set(keys)}
    median = statistics.median(abs(u-v) for _, u, v in source)
    policies["disagreement"] = {r["id"] for r, u, v in tested if abs(u-v) <= median}
    for name, features in (("quality_gain", x_quality), ("full_gain", x_full)):
        model = make_pipeline(StandardScaler(), Ridge(alpha=10))
        model.fit([features(*row) for row in source], error_a - error_b)
        prediction = model.predict([features(*row) for row in tested])
        policies[name] = {key for key, gain in zip(keys, prediction) if gain > 0}
    x = np.array([x_full(*row) for row in source])
    scaler = StandardScaler().fit(x)
    source_x = scaler.transform(x)
    model = LogisticRegression(C=.1, max_iter=1000, random_state=731)
    model.fit(np.vstack([source_x, source_x]), np.repeat([0, 1], len(source_x)),
              sample_weight=np.concatenate([error_b, error_a]))
    probs = model.predict_proba(scaler.transform([x_full(*row) for row in tested]))[:, 1]
    policies["mao"] = {key for key, p in zip(keys, probs) if p > .5}
    policies["oracle"] = {key for key in keys if abs(y[key]-b[key]) < abs(y[key]-a[key])}
    forecast = {name: {key: (b[key] if key in chosen else a[key]) for key in ids}
                for name, chosen in policies.items()}
    mae = {name: statistics.mean(abs(y[key]-p[key]) for key in ids) for name, p in forecast.items()}
    if any(not math.isfinite(score) for score in mae.values()):
        raise ValueError("nonfinite routing error")
    return {"mae": mae, "routes": {name: len(chosen) for name, chosen in policies.items()},
            "all": len(ids), "imaged": len(keys), "inner_rows": len(source),
            "predictions": forecast, "truth": y}


def main():
    import numpy as np

    keys, weather, observations, _ = attr.setup()
    _, geo = base.boundaries(set(keys))
    result_path = attr.OUT / "results.json"
    placebo = PLACEBO / "results.json"
    forecasts = attr.OUT / "predictions.json"
    outcomes = attr.OUT / "outcomes.json"
    if json.loads(result_path.read_bytes())["status"] != "exploratory_scored":
        raise ValueError("the dated crop expert comparison was not scored")
    files = (PLAN, Path(__file__), result_path, placebo, forecasts, outcomes)
    registration = {str(p.relative_to(PLAN.parents[1])): base.prior.digest(p) for p in files}
    marker = OUT / "registration.json"
    if not marker.exists():
        write_private_json(marker, registration)
    if json.loads(marker.read_bytes()) != registration:
        raise ValueError("dated routing registration changed")
    predictions = json.loads(forecasts.read_bytes())["forward_state:catboost"]
    labels = json.loads(outcomes.read_bytes())["outcomes"]
    rows, _ = base.prior.load_rows(labels, observations, weather, geo)
    folds = {}
    for state in sorted(base.STATES):
        train, test = attr.partitions(rows, geo, state, True)
        folds[state] = route(paired_inner(train, geo), test, predictions[state])
    macro = {p: statistics.mean(f["mae"][p] for f in folds.values()) for p in POLICIES}
    rng = np.random.default_rng(731)
    samples = []
    for f in folds.values():
        truth, pred = f["truth"], f["predictions"]
        gain = np.array([abs(truth[k]-pred["always_fuse"][k])-abs(truth[k]-pred["full_gain"][k]) for k in truth])
        draw = rng.integers(len(gain), size=(2000, len(gain)))
        samples.append(gain[draw].mean(axis=1))
    interval = np.quantile(np.mean(samples, axis=0), [.025, .975]).tolist()
    wins = sum(f["mae"]["full_gain"] < f["mae"]["always_fuse"] for f in folds.values())
    summary = {"macro": macro, "states": {s: {k: v for k, v in f.items() if k not in ("truth", "predictions")}
                                         for s, f in folds.items()},
               "full_gain_vs_fusion_interval": interval, "win_states": wins,
               "gate": wins >= 5 and macro["full_gain"] < min(macro["always_fuse"], macro["mao"])}
    write_private_json(OUT / "predictions.json", folds)
    write_private_json(OUT / "results.json", summary)
    print(json.dumps(summary, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
