"""Train a source-stability policy and score frozen predictions on fresh states."""
import argparse
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import statistics

from . import modis_attrition_evaluation as attr
from . import modis_dated_routing as prior_router
from . import modis_extended_evaluation as base
from . import modis_fresh_sources as fresh
from .modis_partial_placebo import learner
from .pilot import write_private_json

OUT = fresh.OUT
POLICIES = ("weather", "always_fuse", "mao", "stability")
SOURCE_OUT = attr.OUT
FALLBACK_PLAN = fresh.PLAN.with_name("FRESH_GEOGRAPHY_SPARSE_IMAGERY.md")


def features(row, weather, fusion):
    # Original monthly vector starts after the two coordinates. Rainfall
    # is field four in each eight-entry month.
    return [fusion - weather, row["quality"][0], row["image"][5], row["image"][10],
            row["base"][22] + row["base"][30]]


def fit_stability(pairs):
    import numpy as np

    vals = np.asarray([features(*p) for p in pairs])
    center = np.median(vals, axis=0)
    iqr = np.quantile(vals, .75, axis=0) - np.quantile(vals, .25, axis=0)
    scale = np.where(iqr > 0, iqr, 1)
    state = np.array([r["state"] for r, _, _ in pairs])
    harm = np.asarray([abs(r["yield"] - b) - abs(r["yield"] - a) for r, a, b in pairs])
    harm = np.clip(harm, -40, 40)
    return {s: ((vals[state == s] - center) / scale, harm[state == s]) for s in sorted(set(state))}, center, scale


def stability_route(model, pair):
    import numpy as np

    groups, center, scale = model
    query = (np.asarray(features(*pair)) - center) / scale
    means = []
    for values, harms in groups.values():
        if len(values) < 8:
            continue
        dist = np.linalg.norm(values - query, axis=1)
        near = np.argsort(dist, kind="stable")[:8]
        if dist[near[-1]] <= 3:
            means.append(float(np.mean(harms[near])))
    # Removing the largest mean yields the lowest leave-one-domain-out mean.
    lower = (sum(means) - max(means)) / (len(means) - 1) if len(means) >= 4 else None
    return lower is not None and lower > 2, len(means), lower


def test_inputs(keys, geometries):
    weather = json.loads((OUT / "weather.json").read_bytes())
    if weather["missing"] or set(weather["county_years"]) != {f"2024:{key}" for key in keys}:
        raise ValueError("fresh weather table incomplete")
    audit = {}
    pinned_files = [OUT / "weather.json", OUT / "timing.json"]
    for state in sorted(fresh.FRESH.values()):
        path = OUT / state / "2024.json"
        stamp = path.with_name("registration.json")
        snapshot = json.loads(path.read_bytes())
        expected = {key for key in keys if fresh.FRESH[key[:2]] == state}
        if set(snapshot["results"]) != expected or snapshot["registration"] != base.prior.digest(stamp):
            raise ValueError("pixel audit is incomplete or registration changed")
        audit.update(snapshot["results"])
        pinned_files.extend((path, stamp))
    rows = []
    for key in keys:
        wx = weather["county_years"][f"2024:{key}"]["monthly"]
        point = geometries[key].representative_point()
        structural = [point.x / 1000, point.y / 1000]
        structural += [wx[m][field] for m in ("4", "5", "6", "7") for field in base.prior.WEATHER_FIELDS]
        rec = audit[key]
        quality, image = base.prior.covariates(rec) if rec["status"] == "eligible" else (None, None)
        rows.append({"id": f"2024:{key}", "fips": key, "state": fresh.FRESH[key[:2]], "base": structural,
                     "quality": quality, "image": image, "imagery_status": rec["status"]})
    return rows, pinned_files


def frozen_source(target_geo):
    source_keys, weather, observations, _ = attr.setup()
    _, geo = base.boundaries(set(source_keys))
    path = SOURCE_OUT / "outcomes.json"
    labels = json.loads(path.read_bytes())["outcomes"]
    rows, _ = base.prior.load_rows(labels, observations, weather, geo)
    rows = [r for r in rows if r["year"] < 2024 and r["released"] < base.prior.CUTOFF
            and all(r["geo"].distance(g) >= 40_000 for g in target_geo.values())]
    if len({r["state"] for r in rows}) != 6:
        raise ValueError("fresh embargo lost a source state")
    return rows, geo


def predict():
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    keys = fresh.roster_keys()
    _, geometry = base.boundaries(set(keys))
    target, receipts = test_inputs(keys, geometry)
    source, geo = frozen_source(geometry)
    eligible = [r for r in source if r["image"] is not None]
    pairs = prior_router.paired_inner(source, geo)
    comparison = fit_stability(pairs)
    f = np.asarray([prior_router.x_full(*p) for p in pairs])
    scaler = StandardScaler().fit(f)
    z = scaler.transform(f)
    losses = [[abs(r["yield"] - b) for r, _, b in pairs], [abs(r["yield"] - a) for r, a, _ in pairs]]
    mao = LogisticRegression(C=.1, max_iter=1000, random_state=731)
    mao.fit(np.vstack([z, z]), np.repeat([0, 1], len(z)), sample_weight=np.concatenate(losses))
    weather_model = learner("catboost")
    weather_model.fit([r["base"] for r in source], [r["yield"] for r in source])
    w = weather_model.predict([r["base"] for r in target])
    fusion_model = learner("catboost")
    fusion_model.fit([r["base"] + r["quality"] + r["image"] for r in eligible], [r["yield"] for r in eligible])
    result = {}
    for row, a in zip(target, w):
        a = float(a)
        b, choose_weather, votes, bound, mao_fuse = a, True, 0, None, False
        if row["image"] is not None:
            b = float(fusion_model.predict([row["base"] + row["quality"] + row["image"]])[0])
            pair = row, a, b
            choose_weather, votes, bound = stability_route(comparison, pair)
            p = mao.predict_proba(scaler.transform([prior_router.x_full(*pair)]))[0, 1]
            mao_fuse = bool(p > .5)
        result[row["id"]] = {"state": row["state"], "imagery_status": row["imagery_status"],
                             "weather": a, "always_fuse": b, "mao": b if mao_fuse else a,
                             "stability": a if choose_weather else b,
                             "stability_uses_weather": choose_weather, "mao_uses_fusion": mao_fuse,
                             "admitted_source_states": votes, "stability_margin": bound}
    evidence = [fresh.PLAN, Path(__file__), Path(prior_router.__file__), Path(attr.__file__),
                Path(fresh.__file__), Path(base.__file__), fresh.OUT / "roster.json",
                SOURCE_OUT / "registration.json", SOURCE_OUT / "outcomes.json", *receipts]
    registration = {"sha256": {str(p.relative_to(fresh.PLAN.parents[1])): base.prior.digest(p) for p in evidence},
                    "libraries": {p: version(p) for p in ("numpy", "scipy", "scikit-learn", "catboost")},
                    "source_rows": [r["id"] for r in source], "source_paired": len(pairs), "counties": keys}
    fresh.freeze(OUT / "model-registration.json", registration)
    fresh.freeze(OUT / "predictions.json", result)
    fresh.freeze(OUT / "score-lock.json", {"predictions": base.prior.digest(OUT / "predictions.json"),
                                          "registration": base.prior.digest(OUT / "model-registration.json")})
    print("Frozen predictions", len(result), "source rows", len(source), "paired source rows", len(pairs), flush=True)


def score(sparse=False):
    import numpy as np

    score_lock = json.loads((OUT / "score-lock.json").read_bytes())
    model = OUT / "model-registration.json"
    path = OUT / "predictions.json"
    if score_lock != {"predictions": base.prior.digest(path), "registration": base.prior.digest(model)}:
        raise ValueError("pre-outcome prediction lock changed")
    keys = fresh.roster_keys()
    registered = json.loads(model.read_bytes())
    if set(keys) != set(registered["counties"]) or any(key[:2] in fresh.RESERVED or key[:2] not in fresh.FRESH for key in keys):
        raise ValueError("would request outcomes outside the fresh roster")
    if any(base.prior.digest(fresh.PLAN.parents[1] / name) != digest for name, digest in registered["sha256"].items()):
        raise ValueError("registered analytic inputs changed after predictions")
    saved = json.loads(path.read_bytes())
    if set(saved) != {f"2024:{key}" for key in keys}:
        raise ValueError("prediction keys differ from the registered roster")
    eligible_counts = Counter(row["state"] for row in saved.values() if row["imagery_status"] == "eligible")
    enough = (sum(eligible_counts.values()) >= 30 and sum(n >= 6 for n in eligible_counts.values()) >= 3
              if sparse else all(eligible_counts[s] >= 6 for s in fresh.FRESH.values()))
    output = OUT / ("sparse-results.json" if sparse else "results.json")
    if sparse:
        baseline = json.loads((OUT / "results.json").read_bytes())
        if baseline["status"] != "insufficient_pixel_support":
            raise ValueError("sparse-imagery analysis requires the recorded source-gate failure")
        receipt = OUT / "sparse-registration.json"
        if not receipt.exists() and (OUT / "fresh-outcomes").exists():
            raise ValueError("sparse source-gate adjustment must precede outcome retrieval")
        fresh.freeze(receipt, {"protocol": base.prior.digest(FALLBACK_PLAN), "prediction_lock": score_lock,
                               "original_result": base.prior.digest(OUT / "results.json")})
    if not enough:
        result = {"status": "insufficient_pixel_support", "eligible": dict(eligible_counts), "passes": False}
        write_private_json(output, result)
        print(json.dumps(result, sort_keys=True), flush=True)
        return
    base.prior.STATES.update(fresh.FRESH)
    base.STATES = set(fresh.FRESH.values())
    base.OUT = OUT / "fresh-outcomes"
    base.labels_v1.RELEASE = {2024: base.labels_v1.RELEASE[2024]}
    objects = base.inventory(keys)
    base.obtain(keys, objects)
    labels = json.loads((base.OUT / "outcomes.json").read_bytes())["outcomes"]
    rng = np.random.default_rng(731)
    by_state, held = {}, {}
    for state in sorted(fresh.FRESH.values()):
        truth = [k for k in saved if saved[k]["state"] == state and labels.get(k, {}).get("status") == "observed"]
        paired = [k for k in truth if saved[k]["imagery_status"] == "eligible"]
        counts = Counter(r["imagery_status"] for r in saved.values() if r["state"] == state)
        row = {"outcomes": len(truth), "paired": len(paired), "planned": sum(counts.values()),
               "source_status": dict(counts), "weather_by_stability": sum(saved[k]["stability_uses_weather"] for k in paired),
               "fused_by_mao": sum(saved[k]["mao_uses_fusion"] for k in paired)}
        by_state[state] = row
        held[state] = truth
    pairs = [row["paired"] for row in by_state.values()]
    paired_ok = (sum(pairs) >= 30 and sum(n >= 6 for n in pairs) >= 3 if sparse else min(pairs) >= 6)
    if not paired_ok or any(row["outcomes"] < 7 for row in by_state.values()):
        result = {"status": "insufficient_joint_support", "states": by_state, "passes": False}
        write_private_json(output, result)
        print(json.dumps(result, sort_keys=True), flush=True)
        return
    draws = {name: [] for name in ("always_fuse", "mao")}
    for state, truth in held.items():
        row = by_state[state]
        error = {p: np.array([abs(labels[k]["yield"] - saved[k][p]) for k in truth]) for p in POLICIES}
        row["mae"] = {p: float(e.mean()) for p, e in error.items()}
        row["mae"]["oracle"] = float(np.minimum(error["weather"], error["always_fuse"]).mean())
        which = rng.integers(len(truth), size=(2000, len(truth)))
        for baseline in draws:
            draws[baseline].append((error[baseline] - error["stability"])[which].mean(axis=1))
    macro = {p: statistics.mean(row["mae"][p] for row in by_state.values()) for p in (*POLICIES, "oracle")}
    intervals = {p: np.quantile(np.mean(d, axis=0), [.025, .975]).tolist() for p, d in draws.items()}
    wins = sum(row["mae"]["stability"] < min(row["mae"]["always_fuse"], row["mae"]["mao"])
               for row in by_state.values())
    gate = wins >= 3 and all(macro[p] - macro["stability"] >= .5 and intervals[p][0] > 0 for p in intervals)
    result = {"status": "scored", "states": by_state, "macro": macro, "intervals": intervals,
              "joint_state_wins": wins, "passes": gate}
    write_private_json(output, result)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("predict", "score", "score-sparse"))
    args = cli.parse_args()
    predict() if args.stage == "predict" else score(args.stage == "score-sparse")
