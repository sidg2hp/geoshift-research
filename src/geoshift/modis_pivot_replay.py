"""Run the preregistered 2024 development replay on already opened receipts."""
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

import numpy as np

from . import modis_complementary_experts as expert
from . import modis_pivot_replication as p
from .modis_fresh_sources import freeze

OUT = p.OUT / "replay-2024"
ARMS = ("aligned", "shuffle", "recipient_only")


def pixels_for_year(year, source, target):
    if year in p.SRC_YEARS:
        return p.load_pixel_year(p.source_pixels.OUT / f"{year}.json", source, year)
    result = {}
    for codes, folder in ((p.previous.fresh.STATES, p.previous.OUT), (p.six_state.STATES, p.six_state.OUT)):
        for state in codes.values():
            keys = {key for key in target if codes.get(key[:2]) == state}
            result.update(p.load_pixel_year(folder / state / "2024.json", keys, 2024))
    return result


def predict(source_keys, target_keys):
    registration = p.OUT / "registration.json"
    match_path = p.OUT / "match-lock.json"
    weather_path = p.OUT / "hrrr-weather.json"
    matches = p.read(match_path)
    if (matches["registration"] != p.digest(registration) or matches["weather"] != p.digest(weather_path)
            or matches["incomplete_2025_states"]):
        raise ValueError("unverified match or source lock")
    weather = p.read(weather_path)["features"]
    history = p.previous.study.historical_levels(source_keys | target_keys, p.previous.history_assets())
    outcomes_path = expert.attr.OUT / "outcomes.json"
    source_outcomes = p.read(outcomes_path)["outcomes"]
    release_cut = datetime(2024, 7, 25, tzinfo=timezone.utc)
    rows = {}
    for year in (*p.SRC_YEARS, 2024):
        keys = source_keys if year in p.SRC_YEARS else target_keys
        pixels = pixels_for_year(year, source_keys, target_keys)
        for key in sorted(keys):
            name = f"{year}:{key}"
            pix = pixels[key]
            quality, image = expert.base.prior.covariates(pix) if pix["status"] == "eligible" else (None, None)
            rows[name] = {"id": name, "key": key, "history": history.get(key), "weather": weather.get(name),
                          "quality": quality, "image": image}

    source = []
    for year in p.SRC_YEARS:
        for key in matches["source_after_embargo"]:
            candidate = rows[f"{year}:{key}"]
            label = source_outcomes.get(candidate["id"], {})
            if label.get("status") != "observed":
                continue
            if datetime.fromisoformat(label["first_release"]) >= release_cut or label["fips"] != key:
                raise ValueError("invalid training outcome release or geography")
            source.append({**candidate, "yield": label["yield"]})
    target = [rows[f"2024:{key}"] for key in sorted(target_keys)]
    matched_source = [r for r in source if r["id"] in matches["donors"][r["id"][:4]]]
    matched_target = [r for r in target if r["id"] in matches["donors"]["2024"]]
    if len(matched_source) < 40 or len({r["key"][:2] for r in matched_source}) < 4:
        raise ValueError("registered matched-source floor failed")
    replacement = median(history[key] for key in matches["source_after_embargo"] if key in history)

    def level(row):
        return replacement if row["history"] is None else row["history"]

    def deviations(cohort):
        return [r["yield"] - level(r) for r in cohort]

    wx_source = [r for r in source if r["weather"] is not None]
    shift = median(deviations(source))
    wx_target = [r for r in target if r["weather"] is not None]

    def wx(row):
        return row["weather"]

    anchor_fit = expert.fit(expert.ridge(), wx_source, wx, deviations(wx_source))
    anchor_delta = expert.vector(anchor_fit, wx_target, wx)
    anchor = {r["id"]: level(r) + anchor_delta.get(r["id"], shift) for r in target}
    baseline = {r["id"]: {"state": p.TARGET_STATES[r["key"][:2]], "anchor": anchor[r["id"]],
                          "matched": r["id"] in matches["donors"]["2024"]} for r in target}

    def features(row, arm):
        vector = [level(row), *row["weather"], *row["quality"]]
        if arm == "aligned":
            vector.extend(row["image"])
        if arm == "shuffle":
            donor = matches["donors"][row["id"][:4]][row["id"]]
            vector.extend(rows[donor]["image"])
        return vector

    for arm in ARMS:
        transform = lambda row: features(row, arm)
        fitted = expert.fit(expert.ridge(), matched_source, transform, deviations(matched_source))
        pred = expert.vector(fitted, matched_target, transform)
        for row in target:
            key = row["id"]
            baseline[key][arm] = level(row) + pred[key] if key in pred else anchor[key]

    evidence = [Path(__file__), registration, match_path, weather_path, outcomes_path, Path(expert.__file__)]
    freeze(OUT / "forecast-lock.json", {"files": {str(f.relative_to(p.ROOT)): p.digest(f) for f in evidence},
                                       "source_rows": [r["id"] for r in source],
                                       "matched_source_rows": [r["id"] for r in matched_source],
                                       "target_predictions": baseline})
    return baseline


def replay_score(predictions):
    roots = (p.previous.OUT, p.six_state.OUT)
    inputs = {}
    outcomes = {}
    for index, root in enumerate(roots):
        digest_file = root / ("history-results.json" if index == 0 else "results.json")
        path = root / "fresh-outcomes" / "outcomes.json"
        if p.digest(path) != p.read(digest_file)["outcomes"]:
            raise ValueError("earlier, already opened 2024 outcome receipt changed")
        rows = p.read(path)["outcomes"]
        if not set(rows) <= set(predictions) or rows.keys() & outcomes.keys():
            raise ValueError("2024 outcome keys are outside the frozen replay or duplicated")
        outcomes.update(rows)
        inputs[str(path.relative_to(p.ROOT))] = p.digest(path)

    grouped = defaultdict(list)
    matched = defaultdict(list)
    for key, pred in predictions.items():
        if outcomes.get(key, {}).get("status") == "observed":
            grouped[pred["state"]].append(key)
            if pred["matched"]:
                matched[pred["state"]].append(key)

    expected_states = set(p.TARGET_STATES.values())
    counts = {s: {"observed": len(grouped[s]), "matched": len(matched[s])} for s in sorted(expected_states)}
    result = {"outcome_receipts": inputs, "states": counts}
    if (sum(len(v) for v in matched.values()) < 30 or sum(len(v) >= 3 for v in matched.values()) < 6
            or any(len(grouped[s]) < 5 for s in expected_states)):
        return {**result, "status": "insufficient_2024_support"}

    rng = np.random.default_rng(731)
    samples = {a: [] for a in ("recipient_only", "shuffle")}
    for state in sorted(expected_states):
        for group, name in ((grouped, "all_observed"), (matched, "matched_only")):
            keys = group[state]
            if not keys:
                continue
            errors = {arm: np.array([abs(outcomes[k]["yield"] - predictions[k][arm]) for k in keys])
                      for arm in ("anchor", *ARMS)}
            counts[state][name] = {arm: float(e.mean()) for arm, e in errors.items()}
            if name == "matched_only":
                indices = rng.integers(len(keys), size=(2000, len(keys)))
                for arm in samples:
                    samples[arm].append((errors[arm] - errors["aligned"])[indices].mean(axis=1))
    result["status"] = "exploratory_2024_replay"
    for group in ("matched_only", "all_observed"):
        scores = [row[group] for row in counts.values() if group in row]
        result[group] = {arm: mean(r[arm] for r in scores) for arm in ("anchor", *ARMS)}
    result["matched_gain_intervals"] = {arm: np.quantile(np.mean(draws, axis=0), [.025, .975]).tolist()
                                        for arm, draws in samples.items()}
    return result


def main():
    source, target = p.register()
    result = replay_score(predict(source, target))
    freeze(OUT / "results.json", result)
    print((OUT / "results.json").read_text(), end="")


if __name__ == "__main__":
    main()
