"""Fixed 2024 weather-track comparison on the previously opened replay."""
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from . import modis_pivot_replay as replay
from .modis_fresh_sources import freeze

p, expert = replay.p, replay.expert
OUT = p.OUT / "retrospective-comparison-2024"


def retrospective(outcome_free, operational):
    source, target = p.register()
    match = p.read(p.OUT / "match-lock.json")
    history = p.previous.study.historical_levels(source | target, p.previous.history_assets())
    rows = {}
    for year in (*p.SRC_YEARS, 2024):
        keys = target if year == 2024 else source
        for key, rec in replay.pixels_for_year(year, source, target).items():
            name = f"{year}:{key}"
            if key not in keys or name not in outcome_free or name not in operational:
                continue
            q, v = expert.base.prior.covariates(rec) if rec["status"] == "eligible" else (None, None)
            weather = outcome_free[name]["monthly"]
            rows[name] = {"id": name, "fips": key, "weather": [weather[str(m)][f] for m in (4, 5, 6, 7)
                                                              for f in expert.base.prior.WEATHER_FIELDS],
                          "quality": q, "image": v}
    forecast_lock = p.read(replay.OUT / "forecast-lock.json")
    labels = p.read(expert.attr.OUT / "outcomes.json")["outcomes"]
    cutoff = datetime(2024, 7, 25, tzinfo=timezone.utc)
    training = [rows[key] for key in forecast_lock["source_rows"] if key in rows]
    matched = [rows[key] for key in forecast_lock["matched_source_rows"] if key in rows]
    if (len(matched) < 40 or len({r["fips"][:2] for r in matched}) < 4
            or any(datetime.fromisoformat(labels[r["id"]]["first_release"]) >= cutoff for r in training)):
        raise ValueError("insufficient or late retrospective source rows")
    held = [rows[f"2024:{k}"] for k in sorted(target) if f"2024:{k}" in rows]
    shuffle_keys = match["donors"]["2024"]
    held_matched = [r for r in held if r["id"] in shuffle_keys]
    replacement = median(history[k] for k in match["source_after_embargo"] if k in history)

    def level(row):
        return history.get(row["fips"], replacement)

    def deviations(data):
        return [labels[r["id"]]["yield"] - level(r) for r in data]

    def wx(row):
        return row["weather"]

    model = expert.fit(expert.ridge(), training, wx, deviations(training))
    delta = expert.vector(model, held, wx)
    output = {r["id"]: {"state": p.TARGET_STATES[r["fips"][:2]], "anchor": level(r) + delta[r["id"]],
                         "matched": r["id"] in shuffle_keys} for r in held}

    def features(row, arm):
        vector = [level(row), *row["weather"], *row["quality"]]
        if arm == "aligned":
            vector.extend(row["image"])
        if arm == "shuffle":
            vector.extend(rows[match["donors"][row["id"][:4]][row["id"]]]["image"])
        return vector

    for arm in replay.ARMS:
        def transform(row):
            return features(row, arm)

        fit = expert.fit(expert.ridge(), matched, transform, deviations(matched))
        pred = expert.vector(fit, held_matched, transform)
        for row in held:
            key = row["id"]
            output[key][arm] = level(row) + pred[key] if key in pred else output[key]["anchor"]
    if set(output) != set(forecast_lock["target_predictions"]):
        raise ValueError("unexpected common weather denominator")
    return output, forecast_lock["target_predictions"], training, matched


def main():
    operational_file = p.OUT / "hrrr-weather.json"
    retrospective_file = p.OUT / "retrospective-nclimgrid.json"
    retrospective_predictions, operational_predictions, training, matched = retrospective(
        p.read(retrospective_file)["features"], p.read(operational_file)["features"])
    paths = (Path(__file__), replay.OUT / "forecast-lock.json", operational_file, retrospective_file,
             p.OUT / "match-lock.json", expert.attr.OUT / "outcomes.json")
    freeze(OUT / "forecast-lock.json", {"files": {str(f.relative_to(p.ROOT)): p.digest(f) for f in paths},
                                       "training_rows": sorted(r["id"] for r in training),
                                       "matched_training_rows": sorted(r["id"] for r in matched),
                                       "predictions": retrospective_predictions})
    results = {"operational": replay.replay_score(operational_predictions),
               "retrospective": replay.replay_score(retrospective_predictions)}
    freeze(OUT / "results.json", results)
    print((OUT / "results.json").read_text(), end="")


if __name__ == "__main__":
    main()
