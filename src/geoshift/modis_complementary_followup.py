"""Screen a second fixed weather library while reusing the paired image predictions."""
import json
from pathlib import Path
import statistics

from . import modis_complementary_experts as first
from . import modis_attrition_evaluation as attr
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-complementary-weather-followup-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/COMPLEMENTARY_EXPERTS_WEATHER_FOLLOWUP.md"


def weather_alternatives(train, test, incumbent):
    import numpy as np
    from sklearn.ensemble import ExtraTreesRegressor
    from sklearn.kernel_ridge import KernelRidge
    from sklearn.neighbors import NearestNeighbors
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    def structural(row):
        return row["base"]

    kernel = make_pipeline(StandardScaler(), KernelRidge(alpha=2, kernel="rbf", gamma=1 / 34))
    forest = ExtraTreesRegressor(n_estimators=192, min_samples_leaf=4, max_features=.75,
                                 random_state=731, n_jobs=1)
    predictions = {"kernel": first.vector(first.fit(kernel, train, structural), test, structural),
                   "extra_trees": first.vector(first.fit(forest, train, structural), test, structural)}

    def context(row):
        return row["base"][:2] + first.physical(row)

    source = [context(r) for r in train]
    scaler = StandardScaler().fit(source)
    neighbors = NearestNeighbors(n_neighbors=12, algorithm="brute").fit(scaler.transform(source))
    distance, indices = neighbors.kneighbors(scaler.transform([context(r) for r in test]))
    labels = np.array([r["yield"] for r in train])
    estimate = np.average(labels[indices], weights=1 / (distance + .5), axis=1)
    predictions["climate_analog"] = dict(zip((r["id"] for r in test), map(float, estimate)))
    predictions["weather_ensemble"] = {
        row["id"]: statistics.mean(p[row["id"]] for p in predictions.values()) for row in test}
    predictions["incumbent_ensemble"] = first.average(incumbent, predictions["weather_ensemble"])
    return predictions


def main():
    rows, geo = first.development_data()
    inputs = [PLAN, Path(__file__), Path(first.__file__), first.OUT / "predictions.json", first.OUT / "results.json",
              first.OUT / "registration.json"]
    receipt = {p.name: first.base.prior.digest(p) for p in inputs}
    marker = OUT / "registration.json"
    if not marker.exists():
        write_private_json(marker, receipt)
    if json.loads(marker.read_bytes()) != receipt:
        raise ValueError("weather follow-up registration changed")
    image_reference = json.loads((first.OUT / "predictions.json").read_bytes())
    reference = json.loads((first.OUT / "results.json").read_bytes())
    reports = {}
    for state, recorded in image_reference.items():
        source, target = attr.partitions(rows, geo, state, True)
        if ([r["id"] for r in source] != recorded["source_rows"] or
                {r["id"]: r["yield"] for r in target} != recorded["truth"]):
            raise ValueError("same-cohort expert inputs changed")
        weather = weather_alternatives(source, target, recorded["weather"]["incumbent"])
        for name, data in weather.items():
            for imaging, imagery in recorded["imagery"].items():
                key = f"{name}:{imaging}"
                reports.setdefault(key, {"states": {}})["states"][state] = first.losses(recorded["truth"], data, imagery)
    for report in reports.values():
        values = report["states"].values()
        macro = {metric: statistics.mean(f[metric] for f in values)
                 for metric in ("weather", "always_fuse", "blend", "oracle")}
        macro["headroom"] = min(macro["weather"], macro["always_fuse"], macro["blend"]) - macro["oracle"]
        macro["headroom_vs_fusion"] = macro["always_fuse"] - macro["oracle"]
        report["macro"] = macro
    passing = sorted(key for key, report in reports.items() if first.qualifying(report, reference["pairs"][first.BASELINE]))
    selected = min(passing, key=lambda p: (reports[p]["macro"]["always_fuse"], reports[p]["macro"]["oracle"], p),
                   default=None)
    write_private_json(OUT / "results.json", {"selected": selected, "passing": passing, "pairs": reports})
    print(json.dumps({"selected": selected, "scores": {k: v["macro"] for k, v in reports.items()}}, sort_keys=True))


if __name__ == "__main__":
    main()
