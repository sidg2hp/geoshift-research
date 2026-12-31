"""Screen an image-independent county productivity expert before routing."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
from statistics import mean, median
from urllib.parse import quote
from urllib.request import urlopen

from . import modis_complementary_experts as first
from . import modis_complementary_preregister as fresh
from .cropnet_pilot import HOST, rows
from .modis_fresh_sources import freeze
from .pilot import PRIVATE

OUT = PRIVATE / "modis-yield-history-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/COMPLEMENTARY_EXPERTS_YIELD_HISTORY.md"
REV = "3087fcfbd17045f88c846797398939b044f496a8"
SIZES = {2017: 132714, 2018: 120466, 2019: 112789, 2020: 149445, 2021: 132142}
ANCHORS = ("history", "history_weather")
IMAGES = ("incumbent", "canopy")


def snapshot(item):
    year, size = item
    name = f"USDA Crop Dataset/Corn/{year}/USDA_Corn_County_{year}.csv"
    url = f"{HOST}/datasets/CropNet/CropNet/resolve/{REV}/{quote(name)}"
    path = OUT / f"{year}.csv"
    if not path.exists():
        with urlopen(url, timeout=30) as source:
            body = source.read(size + 1)
        if len(body) != size:
            raise ValueError("historical yield table size changed")
        pending = path.with_suffix(".partial")
        pending.write_bytes(body)
        pending.replace(path)
    if path.stat().st_size != size:
        raise ValueError("cached historical yield table size changed")
    return path, {"url": url, "bytes": size, "sha256": first.base.prior.digest(path)}


def historical_levels(keys, paths):
    if any(key[:2] in fresh.RESERVE for key in keys):
        raise ValueError("historical input requested for a reserved state")
    by_key = defaultdict(list)
    for path in paths:
        seen = set()
        for row in rows(path.read_bytes()):
            if (row["commodity_desc"], row["reference_period_desc"], row["domain_desc"],
                row["source_desc"], row["agg_level_desc"], row["year"]) != (
                    "CORN", "YEAR", "TOTAL", "SURVEY", "COUNTY", path.stem):
                continue
            key = row["state_ansi"].zfill(2) + row["county_ansi"].zfill(3)
            if key not in keys:
                continue
            try:
                value = float(row["YIELD, MEASURED IN BU / ACRE"].replace(",", ""))
            except ValueError:
                continue
            if not math.isfinite(value) or value <= 0:
                raise ValueError("invalid numeric historical yield")
            if key in seen:
                raise ValueError("duplicate historical yield")
            seen.add(key)
            by_key[key].append(value)
    return {key: median(values) for key, values in by_key.items() if len(values) >= 3}


def anchors(source, target, levels, weather):
    source_with_history = [r for r in source if r["fips"] in levels]
    target_with_history = [r for r in target if r["fips"] in levels]
    if len(source_with_history) < 30:
        raise ValueError("insufficient source yield history for calibration")
    deviations = [r["yield"] - levels[r["fips"]] for r in source_with_history]
    shift = median(deviations)
    model = first.fit(first.ridge(), source_with_history, first.physical, deviations)
    corrections = first.vector(model, target_with_history, first.physical)
    return {
        "history": {**weather, **{r["id"]: levels[r["fips"]] + shift for r in target_with_history}},
        "history_weather": {**weather, **{r["id"]: levels[r["fips"]] + corrections[r["id"]]
                                         for r in target_with_history}},
    }


def develop(paths, inputs):
    rows_, geo = first.development_data()
    levels = historical_levels({r["fips"] for r in rows_}, paths)
    predictions_path = first.OUT / "predictions.json"
    reference_path = first.OUT / "results.json"
    receipts = (PLAN, Path(__file__), Path(first.__file__), Path(first.attr.__file__),
                first.OUT / "registration.json", predictions_path, reference_path, fresh.PLAN,
                fresh.OUT / "registration.json", fresh.OUT / "roster.json")
    registration = {str(p.relative_to(PLAN.parents[1])): first.base.prior.digest(p) for p in receipts}
    freeze(OUT / "registration.json", {"files": registration, "historical_assets": inputs})

    previous = json.loads(predictions_path.read_bytes())
    reference = json.loads(reference_path.read_bytes())["pairs"][first.BASELINE]
    scores = defaultdict(dict)
    coverage = {}
    predictions = {}
    for state, cached in previous.items():
        source, target = first.attr.partitions(rows_, geo, state, True)
        truth = {r["id"]: r["yield"] for r in target}
        if [r["id"] for r in source] != cached["source_rows"] or truth != cached["truth"]:
            raise ValueError("cached imagery forecasts differ from frozen folds")
        coverage[state] = {"source_with_history": sum(r["fips"] in levels for r in source),
                           "source": len(source), "held_with_history": sum(r["fips"] in levels for r in target),
                           "held": len(target)}
        weather = anchors(source, target, levels, cached["weather"]["incumbent"])
        predictions[state] = weather
        for anchor in ANCHORS:
            for image in IMAGES:
                scores[f"{anchor}:{image}"][state] = first.losses(truth, weather[anchor], cached["imagery"][image])

    report = {}
    for name, states in sorted(scores.items()):
        macro = {metric: mean(r[metric] for r in states.values())
                 for metric in ("weather", "always_fuse", "blend", "oracle")}
        macro["headroom"] = min(macro["weather"], macro["always_fuse"], macro["blend"]) - macro["oracle"]
        report[name] = {"macro": macro, "states": states}
    passing = sorted(k for k, value in report.items() if first.qualifying(value, reference))
    selected = min(passing, key=lambda key: (report[key]["macro"]["always_fuse"], report[key]["macro"]["oracle"], key),
                   default=None)
    freeze(OUT / "predictions.json", predictions)
    freeze(OUT / "results.json", {"reference": reference, "pairs": report, "coverage": coverage,
                                "passing": passing, "selected": selected})
    print(json.dumps({"coverage": coverage, "selected": selected,
                      "scores": {key: value["macro"] for key, value in report.items()}}, sort_keys=True))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=5) as workers:
        sources = list(workers.map(snapshot, SIZES.items()))
    paths, inputs = zip(*sources)
    develop(paths, list(inputs))


if __name__ == "__main__":
    main()
