"""Score a prospectively registered fallback policy on the original dated Terra cohort."""
import argparse
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path

from . import modis_extended_evaluation as base
from . import modis_extended_pixels as source
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-attrition-evaluation-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_ATTRITION_POLICY.md"
INPUTS = base.inputs.OUT


def setup():
    keys, weather = base.contexts()
    timing = INPUTS / "timing.json"
    pixel_summary = source.OUT / "summary.json"
    summary = json.loads(pixel_summary.read_bytes())
    if summary["gate"]:
        raise ValueError("primary source gate passed")
    paths = {y: source.OUT / f"{y}.json" for y in base.YEARS}
    observations = {}
    for year, path in paths.items():
        saved = json.loads(path.read_bytes())
        observations[year] = saved["results"]
        if (set(saved["results"]) != set(keys)
                or any(row["status"] not in ("eligible", "below_floor") for row in saved["results"].values())):
            raise ValueError("incomplete original imagery audit")
    old_tree = base.OUT / "tree.json"
    base.OUT = OUT
    new_tree = OUT / "tree.json"
    if not new_tree.exists():
        write_private_json(new_tree, json.loads(old_tree.read_bytes()))
    objects = base.inventory(keys)
    files = [PLAN, Path(__file__), Path(base.__file__), Path(base.prior.__file__), Path(base.labels_v1.__file__),
             base.PLAN, timing, INPUTS / "weather.json", source.OUT / "registration.json",
             pixel_summary, new_tree, PLAN.parents[1] / "uv.lock", *paths.values()]
    contract = {"keys": keys, "revision": base.REV,
                "libraries": {p: version(p) for p in ("numpy", "scipy", "scikit-learn", "catboost")},
                "sha256": {str(p.relative_to(PLAN.parents[1])): base.prior.digest(p) for p in files}}
    marker = OUT / "registration.json"
    if not marker.exists():
        write_private_json(marker, contract)
    if json.loads(marker.read_bytes()) != contract:
        raise ValueError("registered attrition comparison changed")
    return keys, weather, observations, objects


def partitions(rows, geo, state, forward):
    hold = [geometry for key, geometry in geo.items() if base.prior.STATES[key[:2]] == state]
    test = [r for r in rows if r["state"] == state and (not forward or r["year"] == 2024)]
    source = [r for r in rows if r["state"] != state
              and (not forward or (r["year"] < 2024 and r["released"] < base.prior.CUTOFF))
              and all(r["geo"].distance(g) >= 40_000 for g in hold)]
    return source, test


def evaluate(keys, weather, observations):
    _, geo = base.boundaries(set(keys))
    outcomes = OUT / "outcomes.json"
    labels = json.loads(outcomes.read_bytes())["outcomes"]
    rows, support = base.prior.load_rows(labels, observations, weather, geo)
    scenarios, audit = {}, {}
    for regime, forward in (("forward_state", True), ("whole_state", False)):
        partitions_by_state = {state: partitions(rows, geo, state, forward) for state in sorted(base.STATES)}
        scenarios[regime] = partitions_by_state
        audit[regime] = {}
        for state, (train, test) in partitions_by_state.items():
            n_train = Counter(r["state"] for r in train if r["image"] is not None)
            audit[regime][state] = {"source": len(train), "source_eligible": dict(n_train),
                                   "target": len(test), "target_eligible": sum(r["image"] is not None for r in test)}
    status = {"support": support, "fold_support": audit, "outcomes": base.prior.digest(outcomes)}
    if any(f["target"] < 10 or f["target_eligible"] < 10 or sum(f["source_eligible"].values()) < 40
           or len(f["source_eligible"]) < 4 for folds in audit.values() for f in folds.values()):
        return {**status, "status": "insufficient_joint_support"}
    all_folds, forecasts = {}, {}
    for regime, subsets in scenarios.items():
        for model in ("ridge", "catboost"):
            tag = f"{regime}:{model}"
            folds = {state: base.fold(train, test, model) for state, (train, test) in subsets.items()}
            forecasts[tag] = {state: {k: f[k] for k in ("truth", "predictions", "donors")} for state, f in folds.items()}
            all_folds[tag] = {"all": base.macro(folds, "all"), "eligible": base.macro(folds, "eligible"),
                              "intervals": {arm: base.paired_interval(folds, arm) for arm in ("weather", "quality", "shuffle")},
                              "folds": {s: {k: v for k, v in f.items() if k not in ("truth", "predictions", "donors")}
                                        for s, f in folds.items()}}
    ridge, nonlinear = (all_folds[f"forward_state:{model}"] for model in ("ridge", "catboost"))
    wins = sum(f["all"]["fusion"] < f["all"]["weather"] for f in ridge["folds"].values())
    gate = (wins >= 5 and ridge["intervals"]["weather"][0] > 0
            and all(arm in ridge["all"] and ridge["all"]["fusion"] < ridge["all"][arm]
                    for arm in ("weather", "quality", "shuffle"))
            and all(arm in nonlinear["all"] and nonlinear["all"]["fusion"] < nonlinear["all"][arm]
                    for arm in ("weather", "shuffle")))
    write_private_json(OUT / "predictions.json", forecasts)
    return {**status, "status": "exploratory_scored", "results": all_folds, "gate": gate}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("obtain", "evaluate"))
    args = parser.parse_args()
    keys, weather, observations, objects = setup()
    if args.operation == "obtain":
        base.obtain(keys, objects)
    else:
        result = evaluate(keys, weather, observations)
        write_private_json(OUT / "results.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
