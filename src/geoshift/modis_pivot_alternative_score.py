"""Lock and score the fixed day-161 follow-up after both pre-outcome gates."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from shutil import copyfile
from statistics import mean, median

import numpy as np

from . import modis_complementary_experts as expert
from . import modis_mao_override as mao
from . import modis_pivot_alternative_qa as qa

p, OUT, freeze = qa.p, qa.OUT, qa.freeze
BASE = expert.base
MATCHED = ("recipient_only", "shuffle", "aligned")
COMPARATORS = ("recipient_only", "shuffle")
TRACKS = ("operational", "retrospective")
SCORE = OUT / "score"


def gate():
    source, target = qa.study.register()
    locks = {}
    for cohort, keys, years in (("source", source, p.SRC_YEARS), ("target", target, (2025,))):
        path = OUT / cohort / "match-lock.json"
        lock = p.read(path)
        expected = {f"{year}:{k}" for year in years for k in keys}
        donors = lock["donors"]
        if (not lock["support_gate"] or donors.keys() != set(donors.values())
                or not set(donors) <= expected or not set(lock["source_training"]) <= donors.keys()
                or any(k == v or k[:7] != v[:7] for k, v in donors.items())
                or any(p.digest(p.ROOT / name) != value for name, value in lock["files"].items())):
            raise ValueError(f"{cohort} match gate or provenance failed")
        locks[cohort] = lock
    return source, target, locks


def load_features(source, target, locks):
    hrrr_path = p.OUT / "hrrr-weather.json"
    retro_path = p.OUT / "retrospective-nclimgrid.json"
    wx = {"operational": p.read(hrrr_path)["features"],
          "retrospective": {k: [r["monthly"][str(m)][f] for m in (4, 5, 6, 7)
                                for f in BASE.prior.WEATHER_FIELDS]
                            for k, r in p.read(retro_path)["features"].items()}}
    expected = {f"{y}:{k}" for y, group in ((2022, source), (2023, source), (2025, target)) for k in group}
    if not expected <= set(wx["operational"]) & set(wx["retrospective"]):
        raise ValueError("planned weather pair unavailable")
    _, geo = p.inputs.boundaries(source | target)
    allowed = {k for k in source if all(geo[k].distance(geo[t]) >= 40_000 for t in target)}
    history_paths = p.previous.history_assets()
    history = p.previous.study.historical_levels(allowed | target, history_paths)
    replacement = median(history[k] for k in allowed if k in history)
    label_file = expert.attr.OUT / "outcomes.json"
    source_labels = p.read(label_file)["outcomes"]
    cutoff = datetime(2024, 7, 25, tzinfo=timezone.utc)
    rows, training, held = {}, [], []
    for cohort, states, keys, years in (("source", p.SOURCE_STATES, source, p.SRC_YEARS),
                                        ("target", p.TARGET_STATES, target, (2025,))):
        for year in years:
            for code, state in states.items():
                group = {k for k in keys if k[:2] == code}
                path = OUT / cohort / str(year) / state / f"{year}.json"
                for key, pixel in p.load_pixel_year(path, group, year).items():
                    key_id = f"{year}:{key}"
                    quality, image = BASE.prior.covariates(pixel) if pixel["status"] == "eligible" else (None, None)
                    point = geo[key].representative_point()
                    row = {"id": key_id, "state": state, "fips": key, "geo": geo[key],
                           "xy": [point.x / 1000, point.y / 1000], "level": history.get(key, replacement),
                           "image": image, "quality": quality}
                    rows[key_id] = row
                    if cohort == "target":
                        held.append(row)
                        continue
                    label = source_labels.get(key_id, {})
                    if key in allowed and label.get("status") == "observed":
                        if label["fips"] != key or datetime.fromisoformat(label["first_release"]) >= cutoff:
                            raise ValueError("source outcome identity or release differs")
                        row["yield"] = label["yield"]
                        training.append(row)
    source_matches = set(locks["source"]["source_training"])
    if not source_matches <= {r["id"] for r in training}:
        raise ValueError("matched training rows violate the embargo or release rule")
    sources = (hrrr_path, retro_path, label_file, *history_paths)
    return wx, rows, training, held, geo, sources


def forecasts(weather, rows, training, held, source_geometry, donors, source_matches, target_matches):
    def wx(row):
        return weather[row["id"]]

    def inputs(row, arm):
        values = [row["level"], *wx(row), *row["quality"]]
        if arm == "shuffle":
            values.extend(rows[donors[row["id"]]]["image"])
        elif arm != "recipient_only":
            values.extend(row["image"])
        return values

    def fit(train, targets, feature):
        model = expert.fit(expert.ridge(), train, feature, [r["yield"] - r["level"] for r in train])
        pred = expert.vector(model, targets, feature)
        return {r["id"]: r["level"] + pred[r["id"]] for r in targets}

    eligible_train = [r for r in training if r["image"] is not None]
    matched_train = [r for r in training if r["id"] in source_matches]
    matched_target = [r for r in held if r["id"] in target_matches]
    eligible_target = [r for r in held if r["image"] is not None]
    anchor = fit(training, held, wx)
    output = {r["id"]: {"state": r["state"], "anchor": anchor[r["id"]], "matched": r["id"] in target_matches,
                         "eligible": r["image"] is not None} for r in held}
    for arm in (*MATCHED, "always_fuse"):
        train, target = ((eligible_train, eligible_target) if arm == "always_fuse"
                         else (matched_train, matched_target))

        def select(row):
            return inputs(row, arm)

        predictions = fit(train, target, select)
        for key, record in output.items():
            record[arm] = predictions.get(key, anchor[key])

    inner = []

    def fused(row):
        return inputs(row, "always_fuse")

    def routing(row):
        return {**row, "base": row["xy"] + wx(row)}

    for state in sorted(p.SOURCE_STATES.values()):
        held_polygons = [g for key, g in source_geometry.items() if p.SOURCE_STATES[key[:2]] == state]
        available = [r for r in training if r["state"] != state
                     and all(r["geo"].distance(g) >= 40_000 for g in held_polygons)]
        image_train = [r for r in available if r["image"] is not None]
        val = [r for r in eligible_train if r["state"] == state]
        if len(image_train) < 40 or len({r["state"] for r in image_train}) < 4:
            inner = []
            break
        a, b = fit(available, val, wx), fit(image_train, val, fused)
        inner.extend((routing(r), a[r["id"]], b[r["id"]]) for r in val)
    if inner:
        comparator = mao.fit_mao(inner)
        for r in held:
            pred = output[r["id"]]
            a, b = pred["anchor"], pred["always_fuse"]
            pred["mao"] = b if pred["eligible"] and mao.mao_probability(comparator, (routing(r), a, b)) > .5 else a
    return output, len(inner)


def predict():
    source, targets, locks = gate()
    wx, rows, training, held, geo, sources = load_features(source, targets, locks)
    source_geometry = {k: geo[k] for k in source}
    source_matches, target_matches = set(locks["source"]["source_training"]), set(locks["target"]["donors"])
    donors = {**locks["source"]["donors"], **locks["target"]["donors"]}
    preds, inner_counts = {}, {}
    for track in TRACKS:
        preds[track], inner_counts[track] = forecasts(wx[track], rows, training, held, source_geometry,
                                                       donors, source_matches, target_matches)
    files = (Path(__file__), OUT / "registration.json", OUT / "source/match-lock.json", OUT / "target/match-lock.json",
             Path(BASE.__file__), Path(BASE.labels_v1.__file__), Path(expert.__file__), Path(mao.__file__),
             p.ROOT / "uv.lock", *sources)
    freeze(SCORE / "forecast-lock.json", {"files": {str(f.relative_to(p.ROOT)): p.digest(f) for f in files},
                                           "source_rows": sorted(r["id"] for r in training),
                                           "matched_source_rows": sorted(source_matches), "mao_inner_pairs": inner_counts,
                                           "predictions": preds, "label_revision": BASE.REV})
    print("Locked predictions for", len(held), "target counties with", len(source_matches), "matched source yields", flush=True)


def archived_objects(keys):
    objects, locations, locks = {}, {}, {}
    for directory in (p.previous.OUT, p.six_state.OUT):
        source = directory / "fresh-outcomes"
        path = source / "tree.json"
        tree = p.read(path)
        if tree["revision"] != BASE.REV or set(objects) & tree["objects"].keys():
            raise ValueError("previous trees do not form the registered edition")
        locks[str(path.relative_to(p.ROOT))] = p.digest(path)
        objects.update(tree["objects"])
        locations.update({key: source for key in tree["objects"]})
    if set(objects) != set(keys):
        raise ValueError("2025 outcome inventory differs from the registered cohort")
    freeze(BASE.OUT / "tree.json", {"revision": BASE.REV, "objects": objects, "source_trees": locks})
    return objects, locations


def summarize(predictions, labels):
    states = sorted(p.TARGET_STATES.values())
    all_rows, matched_rows = defaultdict(list), defaultdict(list)
    for key, row in predictions.items():
        if labels.get(key, {}).get("status") == "observed":
            all_rows[row["state"]].append(key)
            if row["matched"]:
                matched_rows[row["state"]].append(key)
    counts = {s: {"observed": len(all_rows[s]), "matched": len(matched_rows[s])} for s in states}
    if (min(map(len, (all_rows[s] for s in states))) < 5 or sum(map(len, matched_rows.values())) < 30
            or sum(len(matched_rows[s]) >= 3 for s in states) < 6):
        return {"status": "insufficient_joint_support", "states": counts, "passes": False}
    rng = np.random.default_rng(731)
    draws = {arm: [] for arm in COMPARATORS}
    scores = defaultdict(list)
    arms = ["anchor", *MATCHED, "always_fuse"]
    if "mao" in next(iter(predictions.values())):
        arms.append("mao")
    for state in states:
        for name, group in (("all_observed", all_rows), ("matched_only", matched_rows)):
            ids = group[state]
            if not ids:
                continue
            errors = {arm: np.array([abs(labels[k]["yield"] - predictions[k][arm]) for k in ids]) for arm in arms}
            row = {arm: float(err.mean()) for arm, err in errors.items()}
            counts[state][name] = row
            scores[name].append(row)
            if name == "matched_only":
                sample = rng.integers(len(ids), size=(2000, len(ids)))
                for arm in COMPARATORS:
                    draws[arm].append((errors[arm] - errors["aligned"])[sample].mean(axis=1))
    macro = {name: {arm: mean(r[arm] for r in rows) for arm in arms} for name, rows in scores.items()}
    matched = macro["matched_only"]
    gains = {arm: matched[arm] - matched["aligned"] for arm in COMPARATORS}
    ci = {arm: np.quantile(np.mean(v, axis=0), [.025, .975]).tolist() for arm, v in draws.items()}
    return {"status": "scored", "states": counts, **macro, "gains": gains, "conditional_intervals": ci,
            "passes": all(gains[arm] >= .5 and ci[arm][0] > 0 for arm in COMPARATORS)}


def score():
    _, target, _ = gate()
    path = SCORE / "forecast-lock.json"
    lock = p.read(path)
    ids = {f"2025:{k}" for k in target}
    if (lock["label_revision"] != BASE.REV or any(set(lock["predictions"][track]) != ids for track in TRACKS)
            or any(p.digest(p.ROOT / name) != digest for name, digest in lock["files"].items())):
        raise ValueError("prediction or analysis lock differs from the frozen cohort")
    BASE.OUT = SCORE / "fresh-outcomes"
    BASE.STATES = set(p.TARGET_STATES.values())
    BASE.prior.STATES.update(p.TARGET_STATES)
    original = BASE.labels_v1.select
    BASE.labels_v1.RELEASE = {2025: None}

    def select_edition(document, key):
        result = original(document, key)
        for row in result.values():
            row.pop("first_release", None)
            row["archive_edition"] = "2026-10-17"
        return result

    BASE.labels_v1.select = select_edition
    keys = sorted(target)
    objects, locations = archived_objects(keys)
    freeze(SCORE / "pre-outcome-lock.json", {"forecasts": p.digest(path), "label_tree": p.digest(BASE.OUT / "tree.json")})
    (BASE.OUT / "blobs").mkdir(exist_ok=True)
    for key in keys:
        origin = locations[key] / "blobs" / f"{key}.json"
        dest = BASE.OUT / "blobs" / origin.name
        if objects[key] is not None and origin.is_file() and not dest.exists():
            partial = dest.with_suffix(".partial")
            copyfile(origin, partial)
            partial.replace(dest)
    BASE.obtain(keys, objects)
    outcomes_path = BASE.OUT / "outcomes.json"
    outcomes = p.read(outcomes_path)["outcomes"]
    if not outcomes.keys() <= ids:
        raise ValueError("2025 outcomes exceed the frozen roster")
    result = {track: summarize(lock["predictions"][track], outcomes) for track in TRACKS}
    result["outcome_status"] = dict(Counter(outcomes.get(k, {}).get("status", "absent") for k in ids))
    result["outcomes"] = p.digest(outcomes_path)
    freeze(SCORE / "results.json", result)
    print({k: {a: v for a, v in result[k].items() if a != "states"} for k in TRACKS}, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    stages = {"predict": predict, "score": score}
    cli.add_argument("stage", choices=stages)
    stages[cli.parse_args().stage]()
