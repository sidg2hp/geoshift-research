"""Cross-fit and audit a frozen library of complementary crop expert pairs."""
from collections import defaultdict
from importlib.metadata import version
import json
from pathlib import Path
import statistics

from . import modis_attrition_evaluation as attr
from . import modis_extended_evaluation as base
from .modis_partial_placebo import learner
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-complementary-experts-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/COMPLEMENTARY_EXPERTS_DEVELOPMENT.md"
ANCHORS = ("incumbent", "geography_free", "weather_blend")
IMAGES = ("incumbent", "canopy", "residual", "image_blend")
BASELINE = "incumbent:incumbent"


def physical(row):
    weather = row["base"]
    return [weather[2 + month * 8 + i] for month in range(4) for i in (7, 4, 5, 6)]


def residual_features(row):
    return row["image"] + [row["base"][i] for i in (22, 24, 30, 32)]


def ridge():
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    return make_pipeline(StandardScaler(), Ridge(alpha=10))


def fit(model, source, feature, values=None):
    target = [r["yield"] for r in source] if values is None else values
    return model.fit([feature(r) for r in source], target)


def vector(model, rows, feature):
    if not rows:
        return {}
    return dict(zip((r["id"] for r in rows), map(float, model.predict([feature(r) for r in rows]))))


def average(first, second):
    return {key: (value + second[key]) / 2 for key, value in first.items()}


def geography_free(train, test):
    def no_coords(row):
        return row["base"][2:]

    tree = fit(learner("catboost"), train, no_coords)
    climate = fit(ridge(), train, physical)
    return average(vector(tree, test, no_coords), vector(climate, test, physical))


def crossfit_weather(train, geography):
    result = {}
    for state in sorted({r["state"] for r in train}):
        held = [g for key, g in geography.items() if base.prior.STATES[key[:2]] == state]
        source = [r for r in train if r["state"] != state
                  and all(r["geo"].distance(g) >= 40_000 for g in held)]
        target = [r for r in train if r["state"] == state and r["image"] is not None]
        if target:
            if len(source) < 30 or len({r["state"] for r in source}) < 3:
                raise ValueError("insufficient inner geography support for residual targets")
            result.update(geography_free(source, target))
    if set(result) != {row["id"] for row in train if row["image"] is not None}:
        raise ValueError("eligible residual row not cross-fitted exactly once")
    return result


def forecasts(train, test, geography):
    def structural(row):
        return row["base"]

    def fusion(row):
        return row["base"] + row["quality"] + row["image"]

    def canopy(row):
        return row["base"][2:] + row["quality"] + row["image"]

    first = vector(fit(learner("catboost"), train, structural), test, structural)
    free = geography_free(train, test)
    eligible_train = [r for r in train if r["image"] is not None]
    eligible_test = [r for r in test if r["image"] is not None]
    if len(eligible_train) < 40 or not eligible_test:
        raise ValueError("insufficient imagery on the expert development fold")
    original = vector(fit(learner("catboost"), eligible_train, fusion), eligible_test, fusion)
    optical = vector(fit(learner("catboost"), eligible_train, canopy), eligible_test, canopy)
    crossfit = crossfit_weather(train, geography)
    correction = fit(ridge(), eligible_train, residual_features,
                     [r["yield"] - crossfit[r["id"]] for r in eligible_train])
    adjustment = vector(correction, eligible_test, residual_features)
    weather = {"incumbent": first, "geography_free": free, "weather_blend": average(first, free)}
    imagery = {"incumbent": original, "canopy": optical, "image_blend": average(original, optical),
               "residual": {key: free[key] + .75 * max(-35, min(35, value)) for key, value in adjustment.items()}}
    return weather, imagery


def losses(truth, weather, imagery):
    import numpy as np

    ids = list(truth)
    y = np.array([truth[k] for k in ids])
    a = np.array([weather[k] for k in ids])
    b = np.array([imagery.get(k, weather[k]) for k in ids])
    err_a, err_b = np.abs(y - a), np.abs(y - b)
    return {"weather": float(err_a.mean()), "always_fuse": float(err_b.mean()),
            "blend": float(np.abs(y - (a + b) / 2).mean()),
            "oracle": float(np.minimum(err_a, err_b).mean()),
            "eligible": len(imagery), "observed": len(ids),
            "weather_wins": int((err_a < err_b).sum()), "fusion_wins": int((err_b < err_a).sum())}


def qualifying(report, reference):
    current, old = report["macro"], reference["macro"]
    return (current["always_fuse"] <= old["always_fuse"] - .25
            and current["weather"] <= old["weather"] + .25
            and current["oracle"] <= old["oracle"] - .25
            and current["headroom"] >= old["headroom"] + .25)


def assess(rows, geo):
    reports = defaultdict(dict)
    receipts = {}
    for state in sorted(base.STATES):
        train, test = attr.partitions(rows, geo, state, True)
        weather, imagery = forecasts(train, test, geo)
        truth = {r["id"]: r["yield"] for r in test}
        receipts[state] = {"source_rows": [r["id"] for r in train], "truth": truth, "weather": weather, "imagery": imagery}
        for w in ANCHORS:
            for i in IMAGES:
                reports[w + ":" + i][state] = losses(truth, weather[w], imagery[i])
    summary = {}
    for pair, states in sorted(reports.items()):
        macro = {metric: statistics.mean(f[metric] for f in states.values())
                 for metric in ("weather", "always_fuse", "blend", "oracle")}
        macro["headroom"] = min(macro["weather"], macro["always_fuse"], macro["blend"]) - macro["oracle"]
        macro["headroom_vs_fusion"] = macro["always_fuse"] - macro["oracle"]
        summary[pair] = {"macro": macro, "states": states}
    passing = [pair for pair, report in summary.items() if qualifying(report, summary[BASELINE])]
    preferred = min(passing, key=lambda p: (summary[p]["macro"]["always_fuse"], summary[p]["macro"]["oracle"], p),
                    default=None)
    return {"selected": preferred, "passing": sorted(passing), "pairs": summary}, receipts


def development_data():
    keys, weather, observations, _ = attr.setup()
    _, geo = base.boundaries(set(keys))
    outcomes = attr.OUT / "outcomes.json"
    labels = json.loads(outcomes.read_bytes())["outcomes"]
    rows, _ = base.prior.load_rows(labels, observations, weather, geo)
    return rows, geo


def main():
    rows, geo = development_data()
    paths = [PLAN, Path(__file__), Path(attr.__file__), Path(base.prior.__file__),
             attr.OUT / "registration.json", attr.OUT / "outcomes.json"]
    register = {"inputs": {p.name: base.prior.digest(p) for p in paths},
                "libraries": {package: version(package) for package in ("numpy", "scipy", "scikit-learn", "catboost")}}
    marker = OUT / "registration.json"
    if not marker.exists():
        write_private_json(marker, register)
    if json.loads(marker.read_bytes()) != register:
        raise ValueError("registered expert screen changed")
    summary, receipts = assess(rows, geo)
    score = json.loads((attr.OUT / "results.json").read_bytes())["results"]["forward_state:catboost"]["all"]
    if any(abs(summary["pairs"][BASELINE]["macro"][m] - score["fusion" if m == "always_fuse" else m]) > 1e-9 for m in ("weather", "always_fuse")):
        raise ValueError("same-cohort incumbent failed to replay")
    write_private_json(OUT / "predictions.json", receipts)
    write_private_json(OUT / "results.json", summary)
    print(json.dumps({"selected": summary["selected"], "pairs": {p: r["macro"] for p, r in summary["pairs"].items()}},
                     sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
