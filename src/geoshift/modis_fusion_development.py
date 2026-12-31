"""Fit leakage-audited retrospective crop fusion on development outcomes only."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import statistics

from .modis_panel_preflight import STATES, registered_roster
from .modis_pixel_recovery import OUT as PIXELS
from .modis_weather_anchor import OUT as WEATHER
from .pilot import PRIVATE, write_private_json

DEV = {"MN", "MO", "SD", "WI"}
YEARS = (2022, 2023, 2024)
CUTOFF = datetime(2024, 7, 25, tzinfo=timezone.utc)
OUT = PRIVATE / "modis-fusion-development-v1"
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_DEVELOPMENT_DESIGN.md"
WEATHER_FIELDS = ("tmin_mean", "tmax_mean", "tavg_mean", "tmax_max", "prcp_total", "dry_days", "hot_days", "gdd")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def covariates(image):
    support = image["support"]
    tiles = support["tiles"]
    intended = support["intended"]
    quality = [support["fraction"], support["common_10km_blocks"]]
    for time in ("early", "late"):
        reports = [entry[time] for entry in tiles.values()]
        good = sum(report["good"] for report in reports)
        quality += [good / intended, sum(r["joint"] for r in reports) / intended,
                    min(r["min_day"] for r in reports if r["min_day"] is not None),
                    max(r["max_day"] for r in reports if r["max_day"] is not None)]
    return quality, [value for time in ("early", "late", "delta") for value in image["features"][time]]


def load_rows(labels, pixels, weather, geographies):
    rows = []
    support = defaultdict(Counter)
    expected = {f"{year}:{key}" for year in YEARS for key in geographies if STATES[key[:2]] in DEV}
    if not set(labels) <= expected:
        raise ValueError("label export contains a reserve or unregistered outcome")
    for row_key in sorted(expected):
        year_text, key = row_key.split(":")
        year = int(year_text)
        state = STATES[key[:2]]
        group = support[f"{state}:{year}"]
        group["planned"] += 1
        label = labels.get(row_key)
        if label is None:
            group["outcome_missing"] += 1
            continue
        if label["status"] == "suppressed":
            group["outcome_suppressed"] += 1
            continue
        released = datetime.fromisoformat(label["first_release"])
        value = label["yield"]
        if (label["fips"] != key or label["year"] != year or label["unit"] != "BU / ACRE"
                or label["source"] != "USDA NASS SURVEY CORN GRAIN TOTAL"
                or released.tzinfo is None or released.year <= year
                or not math.isfinite(value) or not 0 < value <= 500):
            raise ValueError("nonconforming USDA county-year outcome")
        group["labeled"] += 1
        point = geographies[key].representative_point()
        climate = weather[row_key]["monthly"]
        base = [point.x / 1000, point.y / 1000]
        for month in ("4", "5", "6", "7"):
            base += [climate[month][field] for field in WEATHER_FIELDS]
        observation = pixels[year][key]
        quality, image = (None, None)
        if observation["status"] == "eligible":
            quality, image = covariates(observation)
            group["eligible"] += 1
        rows.append({"id": row_key, "geo": geographies[key], "point": point, "state": state, "year": year,
                     "fips": key, "released": released, "yield": value, "base": base, "quality": quality,
                     "image": image})
    return rows, dict(support)


def partition(rows, state, forward):
    test = [row for row in rows if row["state"] == state and (not forward or row["year"] == 2024)]
    train = [row for row in rows if row["state"] != state
             and (not forward or (row["year"] < 2024 and row["released"] < CUTOFF))
             and all(row["geo"].distance(target["geo"]) >= 40_000 for target in test)]
    if len(test) < 4 or len(train) < 12 or len({r["state"] for r in train}) < 3:
        raise ValueError("insufficient geographically disjoint source or test support")
    if not {r["fips"] for r in train}.isdisjoint(r["fips"] for r in test):
        raise ValueError("county repeated across a fold boundary")
    return train, test


def assignment(rows):
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    groups = defaultdict(list)
    for row in rows:
        groups[row["state"], row["year"]].append(row)
    mapping = {}
    for group in groups.values():
        costs = np.full((len(group), len(group)), np.inf)
        for i, recipient in enumerate(group):
            for j, donor in enumerate(group):
                distance = recipient["point"].distance(donor["point"])
                support_gap = abs(recipient["quality"][0] - donor["quality"][0])
                if i != j and distance >= 50_000 and support_gap <= .15:
                    costs[i, j] = distance + 100_000 * support_gap
        try:
            row, donor = linear_sum_assignment(costs)
        except ValueError:
            return None
        mapping.update({group[i]["id"]: group[j]["image"] for i, j in zip(row, donor)})
    return mapping


def score_fold(train, test):
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    def fit(source, target, features):
        model = make_pipeline(StandardScaler(), Ridge(alpha=10))
        model.fit([features(row) for row in source], [row["yield"] for row in source])
        return list(map(float, model.predict([features(row) for row in target])))

    sources = [r for r in train if r["image"] is not None]
    eligible = [r for r in test if r["image"] is not None]
    if len(eligible) < 4 or len(sources) < 12:
        raise ValueError("insufficient imagery matched support")
    anchor = fit(train, test, lambda r: r["base"])
    predictions = {"weather": dict(zip((r["id"] for r in test), anchor))}
    specs = {"quality": lambda r: r["base"] + r["quality"],
             "fusion": lambda r: r["base"] + r["quality"] + r["image"]}
    source_swap, test_swap = assignment(sources), assignment(eligible)
    if source_swap is not None and test_swap is not None:
        swaps = {**source_swap, **test_swap}
        specs["shuffle"] = lambda r: r["base"] + r["quality"] + swaps[r["id"]]
    for name, features in specs.items():
        vector = fit(sources, eligible, features)
        predictions[name] = {**predictions["weather"], **dict(zip((r["id"] for r in eligible), vector))}

    def errors(group):
        return {name: statistics.mean(abs(r["yield"] - pred[r["id"]]) for r in group)
                for name, pred in predictions.items()}

    return {"all_mae": errors(test), "paired_mae": errors(eligible), "test": len(test), "eligible": len(eligible),
            "source_count": len(train), "source_eligible": len(sources), "matches_resolved": "shuffle" in predictions}


def experiment(rows):
    report = {}
    for name, forward in (("forward_and_state", True), ("state_only", False)):
        folds = {state: score_fold(*partition(rows, state, forward)) for state in sorted(DEV)}
        macro = {}
        for basis in ("all_mae", "paired_mae"):
            arms = set.intersection(*(set(fold[basis]) for fold in folds.values()))
            macro[basis] = {arm: statistics.mean(fold[basis][arm] for fold in folds.values()) for arm in sorted(arms)}
        report[name] = {"by_state": folds, "macro": macro}
    primary = report["forward_and_state"]
    values = primary["macro"]["all_mae"]
    wins = sum(r["all_mae"]["fusion"] < r["all_mae"]["weather"] for r in primary["by_state"].values())
    gate = wins >= 3 and all(control in values and values["fusion"] < values[control]
                             for control in ("weather", "quality", "shuffle"))
    return {"evaluation": report, "primary_wins_over_weather": wins, "development_gate": gate}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("development_labels", type=Path)
    args = parser.parse_args()
    if not json.loads((PIXELS / "summary.json").read_text())["gate"]:
        raise ValueError("registered pixel qualification did not pass")
    weather = json.loads((WEATHER / "results.json").read_text())
    if weather["missing"]:
        raise ValueError("registered weather qualification did not pass")
    _, projected = registered_roster()
    pixels = {year: json.loads((PIXELS / f"{year}.json").read_text())["results"] for year in YEARS}
    labels = json.loads(args.development_labels.read_text())["outcomes"]
    rows, support = load_rows(labels, pixels, weather["county_years"], projected)
    if any(group["labeled"] < 4 or group["eligible"] < 4 for group in support.values()):
        raise ValueError("development state-year did not meet the registered support floor")
    source_paths = [PROTOCOL, Path(__file__), WEATHER / "results.json", PIXELS / "summary.json",
                    args.development_labels, *(PIXELS / f"{year}.json" for year in YEARS)]
    provenance = {str(p.resolve()): digest(p) for p in source_paths}
    OUT.mkdir(exist_ok=True)
    with (OUT / "registration.json").open("x") as registration:
        json.dump(provenance, registration, sort_keys=True)
    result = {"support": support, "provenance": provenance, **experiment(rows)}
    write_private_json(OUT / "results.json", result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
