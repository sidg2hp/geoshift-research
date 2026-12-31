"""Evaluate the frozen six-state MODIS development cohort."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
from importlib.metadata import version
import json
from pathlib import Path
import statistics
import sys
from urllib.request import Request, urlopen

from . import modis_development_labels as labels_v1
from . import modis_fusion_development as prior
from . import modis_extended_inputs as inputs
from .modis_established_inputs import boundaries
from .modis_extended_pixels import OUT as PIXELS
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-extended-evaluation-v2"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_EXTENDED_DEVELOPMENT_DESIGN.md"
STATES = {"IA", "MN", "MO", "OH", "SD", "WI"}
REPO = "ProductOfAmerica/usda-county-yields"
REV = labels_v1.REVISION
YEARS = (2022, 2023, 2024)
ARMS = ("weather", "quality", "fusion", "shuffle")


def county_path(key):
    return f"data/states/{key[:2]}/counties/{key[2:]}/corn.json"


def contexts():
    prior.STATES.update(inputs.ADDED)
    prior.DEV = STATES
    registration = inputs.OUT / "registration.json"
    keys = json.loads(registration.read_bytes())["keys"]
    if len(keys) != 108 or Counter(prior.STATES[k[:2]] for k in keys) != dict.fromkeys(STATES, 18):
        raise ValueError("unexpected development roster")
    weather = json.loads((inputs.OUT / "weather.json").read_bytes())
    if weather["missing"] or set(weather["county_years"]) != {f"{y}:{k}" for y in YEARS for k in keys}:
        raise ValueError("weather does not match the registered roster")
    return keys, weather["county_years"]


def freeze(keys):
    checks = [PLAN, Path(__file__), Path(prior.__file__), Path(labels_v1.__file__), inputs.OUT / "timing.json",
              inputs.OUT / "weather.json", PIXELS / "registration.json", PIXELS / "summary.json",
              *(PIXELS / f"{y}.json" for y in YEARS), PLAN.parents[1] / "uv.lock", OUT / "tree.json"]
    if not json.loads((PIXELS / "summary.json").read_bytes())["gate"]:
        raise ValueError("extended imagery qualification did not pass")
    record = {"keys": keys, "revision": REV, "python": sys.version.split()[0],
              "libraries": {package: version(package) for package in ("numpy", "scipy", "scikit-learn", "catboost")},
              "files": {p.name: prior.digest(p) for p in checks}}
    path = OUT / "registration.json"
    if not path.exists():
        write_private_json(path, record)
    if json.loads(path.read_bytes()) != record:
        raise ValueError("frozen evaluation source changed")


def bounded(url, limit):
    request = Request(url, headers={"Accept": "application/vnd.github+json"})
    with urlopen(request, timeout=25) as response:
        body = response.read(limit + 1)
        if response.geturl() != url or not 0 < len(body) <= limit:
            raise ValueError("unexpected object response")
    return body


def inventory(keys):
    stored = OUT / "tree.json"
    if stored.exists():
        saved = json.loads(stored.read_bytes())
        if saved["revision"] != REV or set(saved["objects"]) != set(keys):
            raise ValueError("label inventory identity changed")
        return saved["objects"]
    url = f"https://api.github.com/repos/{REPO}/git/trees/{REV}?recursive=1"
    body = bounded(url, 12 * 1024 * 1024)
    tree = json.loads(body)
    if tree["truncated"]:
        raise ValueError("incomplete repository tree")
    expected = {county_path(k): k for k in keys}
    blobs = {expected[x["path"]]: {"oid": x["sha"], "bytes": x["size"]} for x in tree["tree"]
             if x["type"] == "blob" and x["path"] in expected}
    objects = {k: blobs.get(k) for k in keys}
    write_private_json(stored, {"revision": REV, "tree_response_sha256": sha256(body).hexdigest(),
                               "objects": objects})
    return objects


def retrieve(key, receipt):
    if prior.STATES[key[:2]] not in STATES:
        raise ValueError("reserve-state request")
    if receipt is None:
        return {}
    path = OUT / "blobs" / f"{key}.json"
    url = f"https://raw.githubusercontent.com/{REPO}/{REV}/{county_path(key)}"
    content = path.read_bytes() if path.exists() else bounded(url, labels_v1.CAP)
    oid = sha1(f"blob {len(content)}\0".encode() + content).hexdigest()
    if len(content) != receipt["bytes"] or oid != receipt["oid"]:
        raise ValueError("label blob does not match immutable tree entry")
    outcome = labels_v1.select(json.loads(content), key)
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        path.write_bytes(content)
    write_private_json(path.with_suffix(".receipt.json"),
                       {**receipt, "url": url, "sha256": sha256(content).hexdigest()})
    return outcome


def obtain(keys, objects):
    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = {k: v for one in pool.map(lambda key: retrieve(key, objects[key]), keys)
                    for k, v in one.items()}
    write_private_json(OUT / "outcomes.json", {"outcomes": outcomes, "missing_objects": sum(v is None for v in objects.values())})


def fold(train, test, learner):
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    def predict(source, target, features):
        if learner == "ridge":
            model = make_pipeline(StandardScaler(), Ridge(alpha=10))
        else:
            from catboost import CatBoostRegressor
            model = CatBoostRegressor(loss_function="MAE", iterations=300, depth=4,
                                      learning_rate=.04, random_seed=731, thread_count=1,
                                      verbose=False, allow_writing_files=False)
        model.fit([features(row) for row in source], [row["yield"] for row in source])
        return dict(zip((r["id"] for r in target), map(float, model.predict([features(r) for r in target]))))

    source = [r for r in train if r["image"] is not None]
    target = [r for r in test if r["image"] is not None]
    if len(target) < 10 or len(source) < 40 or len({r["state"] for r in source}) < 4:
        raise ValueError("eligible spatial fold does not meet the registered floor")
    weather = predict(train, test, lambda r: r["base"])
    truth = {r["id"]: r["yield"] for r in test}
    arm_predictions = {"weather": weather}
    features = {"quality": lambda r: r["base"] + r["quality"],
                "fusion": lambda r: r["base"] + r["quality"] + r["image"]}
    source_map, target_map = prior.assignment(source), prior.assignment(target)
    donor_ids = None
    if source_map is not None and target_map is not None:
        swaps = {**source_map, **target_map}
        owners = {id(row["image"]): row["id"] for row in source + target}
        donor_ids = {key: owners[id(value)] for key, value in swaps.items()}
        features["shuffle"] = lambda r: r["base"] + r["quality"] + swaps[r["id"]]
    for arm, create in features.items():
        arm_predictions[arm] = {**weather, **predict(source, target, create)}

    def errors(ids):
        return {arm: statistics.mean(abs(truth[key] - p[key]) for key in ids)
                for arm, p in arm_predictions.items()}

    return {"all": errors(list(truth)), "eligible": errors([r["id"] for r in target]),
            "n": len(test), "n_eligible": len(target), "n_source": len(train),
            "predictions": arm_predictions, "truth": truth, "donors": donor_ids}


def macro(folds, selector):
    arms = set.intersection(*(set(r[selector]) for r in folds.values()))
    return {arm: statistics.mean(r[selector][arm] for r in folds.values()) for arm in sorted(arms)}


def paired_interval(folds, control):
    import numpy as np

    if any(control not in f["predictions"] for f in folds.values()):
        return None
    generator = np.random.default_rng(731)
    curves = []
    for f in folds.values():
        y, preds = f["truth"], f["predictions"]
        delta = np.array([abs(y[k] - preds[control][k]) - abs(y[k] - preds["fusion"][k]) for k in y])
        indices = generator.integers(len(delta), size=(2000, len(delta)))
        curves.append(delta[indices].mean(axis=1))
    return np.quantile(np.stack(curves).mean(axis=0), [.025, .975]).tolist()


def evaluate(keys, weather):
    _, geo = boundaries(set(keys))
    pixel = {y: json.loads((PIXELS / f"{y}.json").read_bytes())["results"] for y in YEARS}
    labels = json.loads((OUT / "outcomes.json").read_bytes())["outcomes"]
    rows, support = prior.load_rows(labels, pixel, weather, geo)
    if any(min(group["labeled"], group["eligible"]) < 10 for group in support.values()):
        return {"status": "insufficient_joint_support", "support": support}
    results, exports = {}, {}
    for regime, forward in (("forward_state", True), ("whole_state", False)):
        for learner in ("ridge", "catboost"):
            tag = f"{regime}:{learner}"
            folds = {state: fold(*prior.partition(rows, state, forward), learner) for state in sorted(STATES)}
            exports[tag] = {state: {k: f[k] for k in ("truth", "predictions", "donors")} for state, f in folds.items()}
            results[tag] = {"all": macro(folds, "all"), "eligible": macro(folds, "eligible"),
                            "intervals": {arm: paired_interval(folds, arm) for arm in ("weather", "quality", "shuffle")},
                            "folds": {state: {k: v for k, v in f.items() if k not in ("truth", "predictions", "donors")}
                                      for state, f in folds.items()}}
    ridge, nonlinear = (results[f"forward_state:{learner}"] for learner in ("ridge", "catboost"))
    wins = sum(f["all"]["fusion"] < f["all"]["weather"] for f in ridge["folds"].values())
    gate = (wins >= 5 and ridge["intervals"]["weather"][0] > 0
            and all(arm in ridge["all"] and ridge["all"]["fusion"] < ridge["all"][arm]
                    for arm in ("weather", "quality", "shuffle"))
            and all(arm in nonlinear["all"] and nonlinear["all"]["fusion"] < nonlinear["all"][arm]
                    for arm in ("weather", "shuffle")))
    write_private_json(OUT / "predictions.json", exports)
    return {"status": "development_scored", "support": support, "results": results, "gate": gate}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("obtain", "evaluate"))
    args = parser.parse_args()
    keys, weather = contexts()
    objects = inventory(keys)
    freeze(keys)
    if args.action == "obtain":
        obtain(keys, objects)
    else:
        evaluation = {**evaluate(keys, weather), "registration": prior.digest(OUT / "registration.json"),
                      "outcomes": prior.digest(OUT / "outcomes.json")}
        write_private_json(OUT / "results.json", evaluation)
        print(json.dumps(evaluation, sort_keys=True))


if __name__ == "__main__":
    main()
