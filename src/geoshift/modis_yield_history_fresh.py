"""Run the prediction-locked fresh comparison for a qualified history pair."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
import json
from pathlib import Path
from statistics import mean

from . import modis_complementary_preregister as fresh
from . import modis_fresh_router as router
from . import modis_fresh_sources as audit
from . import modis_yield_history as study

OUT = fresh.OUT
ROOT = study.PLAN.parents[1]
BASE = study.first.base
DIGEST = BASE.prior.digest
POLICIES = ("weather", "always_fuse", "blend", "mao", "stability")
BASELINES = ("always_fuse", "mao")


def read(path):
    return json.loads(path.read_bytes())


def qualification():
    result_file = study.OUT / "results.json"
    results = read(result_file)
    pair = results["selected"]
    if pair not in results["passing"] or not study.first.qualifying(results["pairs"][pair], results["reference"]):
        raise ValueError("development oracle gate is closed")
    keys = sorted(fresh.freeze_roster())
    if {k[:2] for k in keys} != set(fresh.STATES) or any(k[:2] in fresh.RESERVE for k in keys):
        raise ValueError("outcome or source request outside fresh geography")
    lock = {"selected": pair, "development_results": DIGEST(result_file),
            "addendum": DIGEST(study.PLAN), "roster": DIGEST(OUT / "roster.json")}
    audit.freeze(OUT / "expert-lock.json", lock)
    return keys, pair


def history_assets():
    registration = read(study.OUT / "registration.json")
    if any(DIGEST(ROOT / p) != sha for p, sha in registration["files"].items()):
        raise ValueError("development inputs changed after expert selection")
    assets = [study.OUT / f"{year}.csv" for year in study.SIZES]
    if [DIGEST(path) for path in assets] != [row["sha256"] for row in registration["historical_assets"]]:
        raise ValueError("historical archive differs from development")
    return assets


def forecasts(source, target, levels, pair):
    anchor, image = pair.split(":")
    first = study.first

    def weather(row):
        return row["base"]

    def imagery(row):
        base = row["base"][2:] if image == "canopy" else row["base"]
        return base + row["quality"] + row["image"]

    usable_source = [r for r in source if r["image"] is not None]
    usable_target = [r for r in target if r["image"] is not None]
    if len(usable_source) < 30 or len(source) < 40 or len({r["state"] for r in source}) < 3:
        raise ValueError("insufficient expert training support")
    predictions = first.vector(first.fit(first.learner("catboost"), source, weather), target, weather)
    anchor_scores = study.anchors(source, target, levels, predictions)[anchor]
    image_scores = first.vector(first.fit(first.learner("catboost"), usable_source, imagery), usable_target, imagery)
    return anchor_scores, image_scores


def inner_pairs(source, geometry, levels, pair):
    result = []
    for state in sorted({r["state"] for r in source}):
        footprints = [g for key, g in geometry.items() if BASE.prior.STATES[key[:2]] == state]
        train = [r for r in source if r["state"] != state
                 and all(r["geo"].distance(g) >= 40_000 for g in footprints)]
        held = [r for r in source if r["state"] == state and r["image"] is not None]
        a, b = forecasts(train, held, levels, pair)
        result.extend((r, a[r["id"]], b[r["id"]]) for r in held)
    ids = [r["id"] for r, _, _ in result]
    if len(ids) != len(set(ids)) or set(ids) != {r["id"] for r in source if r["image"] is not None}:
        raise ValueError("inner forecasts failed state-disjoint coverage")
    return result


def enough(counts):
    return sum(counts.values()) >= 24 and sum(n >= 5 for n in counts.values()) >= 3


def audit_pixels(keys, _pair):
    audit.OUT, audit.FRESH, audit.PLAN = OUT, fresh.STATES, fresh.PLAN
    with ProcessPoolExecutor(max_workers=len(fresh.STATES)) as pool:
        jobs = {s: pool.submit(audit.audit, keys, s) for s in fresh.STATES.values()}
        for state, job in jobs.items():
            job.result()
            print("Pixel audit saved", state, flush=True)


def predict(keys, pair):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    router.OUT, audit.FRESH = OUT, fresh.STATES
    BASE.prior.STATES.update(fresh.STATES)
    _, geo = BASE.boundaries(set(keys))
    target, receipts = router.test_inputs(keys, geo)
    eligible = Counter(r["state"] for r in target if r["image"] is not None)
    if not enough(eligible):
        result = {"status": "insufficient_pixel_support", "eligible": dict(eligible), "passes": False}
        audit.freeze(OUT / "history-results.json", result)
        print(json.dumps(result, sort_keys=True))
        return
    source, source_geo = router.frozen_source(geo)
    paths = history_assets()
    levels = study.historical_levels({r["fips"] for r in source + target}, paths)
    pairs = inner_pairs(source, source_geo, levels, pair)
    stability = router.fit_stability(pairs)
    full = router.prior_router.x_full
    x = np.asarray([full(*p) for p in pairs])
    scaler = StandardScaler().fit(x)
    z = scaler.transform(x)
    error_fusion = [abs(r["yield"] - b) for r, _, b in pairs]
    error_anchor = [abs(r["yield"] - a) for r, a, _ in pairs]
    mao = LogisticRegression(C=.1, max_iter=1000, random_state=731)
    mao.fit(np.vstack([z, z]), np.repeat([0, 1], len(z)), sample_weight=error_fusion + error_anchor)
    anchors, images = forecasts(source, target, levels, pair)
    predictions = {}
    for row in target:
        key = row["id"]
        a = anchors[key]
        b = images.get(key, a)
        stability_fuses, mao_fuses, admitted, margin = False, False, 0, None
        if key in images:
            example = row, a, b
            defers, admitted, margin = router.stability_route(stability, example)
            stability_fuses = not defers
            mao_fuses = bool(mao.predict_proba(scaler.transform([full(*example)]))[0, 1] > .5)
        predictions[key] = {"state": row["state"], "imagery_status": row["imagery_status"],
                            "history_available": row["fips"] in levels, "weather": a, "always_fuse": b,
                            "blend": (a + b) / 2, "stability": b if stability_fuses else a,
                            "mao": b if mao_fuses else a, "stability_fuses": stability_fuses,
                            "mao_fuses": mao_fuses, "admitted_states": admitted, "margin": margin}

    files = [fresh.PLAN, study.PLAN, Path(__file__), Path(fresh.__file__), Path(study.__file__),
             Path(study.first.__file__), Path(router.__file__), Path(audit.__file__),
             Path(router.prior_router.__file__), Path(BASE.__file__), Path(BASE.labels_v1.__file__),
             Path(study.first.attr.__file__), OUT / "expert-lock.json", OUT / "roster.json",
             OUT / "registration.json", study.OUT / "registration.json", study.OUT / "results.json",
             router.SOURCE_OUT / "registration.json", router.SOURCE_OUT / "outcomes.json", *receipts, *paths]
    registration = {"files": {str(p.relative_to(ROOT)): DIGEST(p) for p in files}, "keys": keys, "pair": pair,
                    "libraries": {p: version(p) for p in ("numpy", "scipy", "scikit-learn", "catboost")},
                    "source_rows": [r["id"] for r in source], "source_paired": len(pairs)}
    audit.freeze(OUT / "history-model-registration.json", registration)
    audit.freeze(OUT / "history-predictions.json", predictions)
    audit.freeze(OUT / "history-score-lock.json", score_lock())
    print("Predictions locked", len(predictions), "source rows", len(source), "paired inner rows", len(pairs),
          "eligible fresh rows", dict(eligible), flush=True)


def score_lock():
    return {name: DIGEST(OUT / f"history-{name}.json") for name in ("model-registration", "predictions")}


def evaluate(predictions, outcomes):
    import numpy as np

    endpoints = np.random.default_rng(731)
    groups, by_state = {}, {}
    for state in sorted(fresh.STATES.values()):
        planned = [k for k, row in predictions.items() if row["state"] == state]
        observed = [k for k in planned if outcomes.get(k, {}).get("status") == "observed"]
        paired = [k for k in observed if predictions[k]["imagery_status"] == "eligible"]
        groups[state] = observed
        by_state[state] = {"planned": len(planned), "observed": len(observed), "paired": len(paired),
                           "source_status": dict(Counter(predictions[k]["imagery_status"] for k in planned)),
                           "history_available": sum(predictions[k]["history_available"] for k in planned),
                           "stability_fuses": sum(predictions[k]["stability_fuses"] for k in paired),
                           "mao_fuses": sum(predictions[k]["mao_fuses"] for k in paired)}
    if any(len(keys) < 7 for keys in groups.values()) or not enough({s: r["paired"] for s, r in by_state.items()}):
        return {"status": "insufficient_joint_support", "states": by_state, "passes": False}
    draws = {baseline: [] for baseline in BASELINES}
    for state, keys in groups.items():
        errors = {p: np.array([abs(outcomes[k]["yield"] - predictions[k][p]) for k in keys]) for p in POLICIES}
        errors["oracle"] = np.minimum(errors["weather"], errors["always_fuse"])
        by_state[state]["mae"] = {name: float(values.mean()) for name, values in errors.items()}
        which = endpoints.integers(len(keys), size=(2000, len(keys)))
        by_state[state]["gains"] = {}
        for name in BASELINES:
            gain = errors[name] - errors["stability"]
            by_state[state]["gains"][name] = float(gain.mean())
            draws[name].append(gain[which].mean(axis=1))

    macro = {name: mean(row["mae"][name] for row in by_state.values()) for name in (*POLICIES, "oracle")}
    gains = {name: macro[name] - macro["stability"] for name in BASELINES}
    intervals = {name: np.quantile(np.mean(values, axis=0), [.025, .975]).tolist() for name, values in draws.items()}
    wins = sum(all(g > 0 for g in row["gains"].values()) for row in by_state.values())
    passes = wins >= 3 and all(gains[name] >= .5 and intervals[name][0] > 0 for name in BASELINES)
    return {"status": "scored", "states": by_state, "macro": macro, "gains": gains, "intervals": intervals,
            "joint_state_wins": wins, "passes": passes,
            "headroom": min(macro[k] for k in ("weather", "always_fuse", "blend")) - macro["oracle"],
            "main_track_signal": passes and macro["stability"] < macro["blend"]}


def score(keys, pair):
    if read(OUT / "history-score-lock.json") != score_lock():
        raise ValueError("fresh prediction lock changed")
    registration = read(OUT / "history-model-registration.json")
    if keys != registration["keys"] or pair != registration["pair"]:
        raise ValueError("fresh prediction roster or expert pair changed")
    if any(DIGEST(ROOT / name) != sha for name, sha in registration["files"].items()):
        raise ValueError("fresh analytic inputs changed after prediction lock")
    predictions = read(OUT / "history-predictions.json")
    if set(predictions) != {f"2024:{key}" for key in keys}:
        raise ValueError("unexpected prediction IDs")
    if any(row["state"] != fresh.STATES[key[5:7]] for key, row in predictions.items()):
        raise ValueError("prediction state disagrees with its county")
    if not enough(Counter(row["state"] for row in predictions.values() if row["imagery_status"] == "eligible")):
        raise ValueError("fresh pixel support gate closed")
    BASE.prior.STATES.update(fresh.STATES)
    BASE.STATES = set(fresh.STATES.values())
    BASE.OUT = OUT / "fresh-outcomes"
    BASE.labels_v1.RELEASE = {2024: BASE.labels_v1.RELEASE[2024]}
    label_objects = BASE.inventory(keys)
    BASE.obtain(keys, label_objects)
    outcome_file = BASE.OUT / "outcomes.json"
    outcomes = read(outcome_file)["outcomes"]
    if not set(outcomes) <= set(predictions):
        raise ValueError("outcome outside prediction lock")
    result = evaluate(predictions, outcomes)
    result["outcomes"] = DIGEST(outcome_file)
    audit.freeze(OUT / "history-results.json", result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    operations = {"audit": audit_pixels, "predict": predict, "score": score}
    parser.add_argument("stage", choices=operations)
    args = parser.parse_args()
    qualified_keys, selected_pair = qualification()
    operations[args.stage](qualified_keys, selected_pair)
