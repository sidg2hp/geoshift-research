"""Score the registered development-only same-place aerial vintage control."""
import argparse
from collections import defaultdict
from datetime import date
import json
import math
from pathlib import Path
import statistics

from .aerial import PIXELS
from .aerial_encoder import MODEL, digest, encoder, rgb_tensor
from .aerial_pilot import matched_shuffle
from .aerial_precision import DRAWS, RNG_SEED
from .aerial_temporal_source import OUT, audit
from .benchmark import cross_geo, macro, metrics, model_prediction, tabular
from .imagery import key_for
from .pilot import write_private_json


def dispersion(groups):
    import numpy as np

    rng = np.random.default_rng(RNG_SEED)
    replicates = []
    for _ in range(DRAWS):
        city_means = []
        for cells in groups.values():
            blocks = list(cells.values())
            selection = rng.integers(len(blocks), size=len(blocks))
            candidates = [loss for i in selection for loss in blocks[i]]
            city_means.append(np.mean(candidates, axis=0))
        replicates.append(np.mean(city_means, axis=0))
    return {arm: float(sd) for arm, sd in
            zip(("anchor", "older", "shuffle"), np.std(replicates, axis=0, ddof=1))}


def score(rows):
    from sklearn.decomposition import PCA

    shuffled = matched_shuffle(rows)
    if shuffled is None:
        return {"status": "matched_shuffle_unavailable"}
    results, deltas = {}, {}
    prediction_export = {}
    for market in sorted({r["market"] for r in rows}):
        train, test = cross_geo(rows, market)
        paired = train + test
        keys = [key_for(r) for r in paired]
        pca = PCA(n_components=8, svd_solver="full").fit([r["summary"] for r in train])
        arms = {"older": [r["older"] for r in paired], "recent": [r["summary"] for r in paired],
                "shuffle": [shuffled[k] for k in keys]}
        values = {"anchor": model_prediction(train, test, tabular)}
        for name, arm in arms.items():
            reduced = dict(zip(keys, pca.transform(arm)))
            values[name] = model_prediction(train, test, lambda r: [*tabular(r), *reduced[key_for(r)]])
        results[market] = {name: metrics(test, predictions) for name, predictions in values.items()}
        deltas[market] = defaultdict(list)
        for index, row in enumerate(test):
            truth = math.log(row["price_eur"])
            prediction = {name: vector[index] for name, vector in values.items()}
            prediction_export[key_for(row)] = prediction
            loss = abs(truth - prediction["recent"])
            block = (row["x"] // PIXELS, row["y"] // PIXELS)
            deltas[market][block].append([abs(truth - prediction[name]) - loss
                                           for name in ("anchor", "older", "shuffle")])
    overall = macro(results)
    recent = overall["recent"]["log_mae"]
    wins = sum(city["recent"]["log_mae"] < city["older"]["log_mae"] for city in results.values())
    gate = (all(recent < overall[arm]["log_mae"] for arm in ("anchor", "older", "shuffle")) and wins >= 2)
    return {"status": "development_scored", "by_commune": results, "macro": overall,
            "wins_over_older": wins, "new_recency_study_gate": gate,
            "fixed_fit_paired_block_sd": dispersion(deltas), "resampling_draws": DRAWS,
            "predictions": prediction_export}


def describe_dates(rows, source):
    grouped = defaultdict(list)
    for row in rows:
        dates = source[key_for(row)]
        old = date.fromisoformat(dates["old_upper"])
        recent = date.fromisoformat(dates["recent_upper"])
        sale = date.fromisoformat(row["t0"])
        grouped[row["market"]].append((sale - old, sale - recent, old.month, recent.month))
    return {market: {"median_old_age_days": statistics.median(e[0].days for e in entries),
                     "median_recent_age_days": statistics.median(e[1].days for e in entries),
                     "month_pairs": [list(pair) for pair in sorted({(e[2], e[3]) for e in entries})]}
            for market, entries in grouped.items()}


def run(replay):
    summary, paired = audit()
    gate = all(v["paired"] >= 12 and summary["paired_cells"][market] >= 5
               for market, v in summary["by_commune"].items())
    if not gate:
        return {**summary, "status": "insufficient_paired_spatial_support"}
    snapshot = OUT / "embeddings.json"
    registration = OUT / "analysis-registration.json"
    provenance = {"acquisition": digest(OUT / "registration.json"), "audit": digest(OUT / "audit.json"),
                  "analysis": digest(Path(__file__)), "checkpoint": digest(MODEL / "model.safetensors"),
                  "checkpoint_config": digest(MODEL / "config.json")}
    if replay:
        if json.loads(registration.read_text()) != provenance:
            raise ValueError("temporal score registration changed")
        stored = json.loads(snapshot.read_text())
    else:
        import torch

        with registration.open("x") as handle:
            json.dump(provenance, handle, sort_keys=True)
        model = encoder()
        stored = {}
        with torch.inference_mode():
            for row, older, recent in paired:
                values = []
                for image in (older, recent):
                    result = model(pixel_values=torch.from_numpy(rgb_tensor(image)).unsqueeze(0))
                    value = result.last_hidden_state[0, 0]
                    if value.shape != (384,) or not torch.isfinite(value).all():
                        raise ValueError("invalid temporal embedding")
                    values.append(value.tolist())
                stored[key_for(row)] = values
        write_private_json(snapshot, stored)
    rows = [{**row, "older": stored[key_for(row)][0], "summary": stored[key_for(row)][1]}
            for row, _, _ in paired]
    scores = score(rows)
    predictions = scores.pop("predictions", {})
    results = {**summary, **scores, "vintage_timing": describe_dates(
        rows, json.loads((OUT / "audit.json").read_text())["rows"])}
    if replay:
        if (json.loads((OUT / "results.json").read_text()) != results
                or json.loads((OUT / "predictions.json").read_text()) != predictions):
            raise ValueError("temporal results differ on replay")
    else:
        write_private_json(OUT / "results.json", results)
        write_private_json(OUT / "predictions.json", predictions)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true")
    print(json.dumps(run(parser.parse_args().replay), sort_keys=True))
