"""Execute the registered six-state, prediction-locked Mao override trial."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import numpy as np

from . import modis_mao_override as method
from . import modis_mao_override_preregister as registered
from . import modis_yield_history_fresh as history

OUT = registered.OUT
BASE = history.BASE
STATES = registered.STATES
POLICIES = ("anchor", "always_fuse", "mao", "override", "blend")
BASELINES = ("mao", "always_fuse")
PIXELS = OUT / "pixel-summary.json"
MODEL = OUT / "model-registration.json"
PREDICTIONS = OUT / "predictions.json"
LOCK = OUT / "score-lock.json"
RESULT = OUT / "results.json"


def enough(counts):
    return sum(counts.values()) >= 24 and sum(n >= 4 for n in counts.values()) >= 4


def audit_pixels(keys):
    audit = registered.audit
    audit.OUT, audit.FRESH, audit.PLAN = OUT, STATES, registered.PLAN
    with ProcessPoolExecutor(max_workers=len(STATES)) as pool:
        jobs = {s: pool.submit(audit.audit, keys, s) for s in STATES.values()}
        for state, job in jobs.items():
            job.result()
            print("Finished pixel QA", state, flush=True)


def pixel_summary(keys):
    results = {}
    for fips, state in STATES.items():
        path = OUT / state / "2024.json"
        summary = history.read(path)
        contract_path = path.with_name("registration.json")
        contract = history.read(contract_path)
        expected = [key for key in keys if key[:2] == fips]
        if (set(summary["results"]) != set(expected)
                or contract["county_keys"] != expected
                or contract["max_range_bytes_per_year"] != registered.audit.CAP
                or summary["registration"] != history.DIGEST(contract_path)
                or summary["reserved_bytes"] > registered.audit.CAP):
            raise ValueError("pixel audit does not match its frozen county and transport contract")
        results[state] = {"counts": dict(Counter(r["status"] for r in summary["results"].values())),
                          "reserved_bytes": summary["reserved_bytes"]}
    passes = enough({s: report["counts"].get("eligible", 0) for s, report in results.items()})
    report = {"status": "qualified" if passes else "insufficient_pixel_support", "states": results}
    registered.audit.freeze(PIXELS, report)
    return report


def lock_hashes():
    return {"model": history.DIGEST(MODEL), "predictions": history.DIGEST(PREDICTIONS)}


def predict(keys):
    if pixel_summary(keys)["status"] != "qualified":
        print(PIXELS.read_text(), end="")
        return

    history.router.OUT, registered.audit.FRESH = OUT, STATES
    BASE.prior.STATES.update(STATES)
    _, geometry = BASE.boundaries(set(keys))
    target, receipts = history.router.test_inputs(keys, geometry)
    source, source_geo = history.router.frozen_source(geometry)
    pair = history.read(OUT / "registration.json")["expert_pair"]
    paths = history.history_assets()
    levels = history.study.historical_levels({r["fips"] for r in source + target}, paths)
    paired = history.inner_pairs(source, source_geo, levels, pair)
    mao, override = method.fit_mao(paired), method.fit_override(paired)
    anchors, images = history.forecasts(source, target, levels, pair)
    predictions = {}
    for row in target:
        key = row["id"]
        a = anchors[key]
        b = images.get(key, a)
        mao_fuses, override_fuses = False, False
        admitted, margin, probability = 0, None, None
        if key in images:
            example = row, a, b
            probability = method.mao_probability(mao, example)
            mao_fuses = probability > .5
            override_fuses, admitted, margin = method.choose(override, example, mao_fuses)
        predictions[key] = {"state": row["state"], "imagery_status": row["imagery_status"],
                            "history_available": row["fips"] in levels, "anchor": a, "always_fuse": b,
                            "mao": b if mao_fuses else a, "override": b if override_fuses else a,
                            "blend": (a + b) / 2, "mao_fuses": mao_fuses, "override_fuses": override_fuses,
                            "admitted_states": admitted, "override_margin": margin, "mao_p_fuse": probability}

    evidence = [Path(__file__), OUT / "registration.json", OUT / "roster.json", PIXELS,
                history.router.SOURCE_OUT / "registration.json", history.router.SOURCE_OUT / "outcomes.json",
                Path(BASE.prior.__file__), Path(history.study.first.learner.__code__.co_filename),
                Path(registered.audit.pixels.__file__), *receipts, *paths,
                *sorted(OUT.glob("catalog-*.json")), *sorted((OUT / "headers").glob("*.json"))]
    metadata = {"files": {str(p.resolve().relative_to(history.ROOT)): history.DIGEST(p) for p in evidence},
                "keys": keys, "expert_pair": pair, "source_rows": [r["id"] for r in source],
                "inner_paired_rows": [r["id"] for r, _, _ in paired],
                "libraries": history.read(OUT / "registration.json")["libraries"]}
    if (OUT / "fresh-outcomes").exists() and not LOCK.exists():
        raise ValueError("outcome directory exists before prediction lock")
    registered.audit.freeze(MODEL, metadata)
    registered.audit.freeze(PREDICTIONS, predictions)
    locked_at = (history.read(LOCK)["locked_at_ist"] if LOCK.exists()
                 else datetime.now(ZoneInfo("Asia/Kolkata")).isoformat())
    registered.audit.freeze(LOCK, {**lock_hashes(), "locked_at_ist": locked_at})
    print("Locked", len(predictions), "predictions using", len(source), "released source rows and",
          len(paired), "paired inner rows", flush=True)


def route_counts(predictions):
    return {"admitted_at_least_four": sum(r["admitted_states"] >= 4 for r in predictions),
            "mao_fuses": sum(r["mao_fuses"] for r in predictions),
            "override_fuses": sum(r["override_fuses"] for r in predictions),
            "overrides": sum(r["mao_fuses"] != r["override_fuses"] for r in predictions)}


def evaluate(predictions, outcomes):
    groups, states = {}, {}
    for state in sorted(STATES.values()):
        planned = [k for k, r in predictions.items() if r["state"] == state]
        observed = [k for k in planned if outcomes.get(k, {}).get("status") == "observed"]
        eligible = [k for k in planned if predictions[k]["imagery_status"] == "eligible"]
        paired = [k for k in observed if predictions[k]["imagery_status"] == "eligible"]
        groups[state] = observed
        states[state] = {"planned": len(planned), "observed": len(observed), "paired": len(paired),
                         "history_available": sum(predictions[k]["history_available"] for k in planned),
                         "source_status": dict(Counter(predictions[k]["imagery_status"] for k in planned)),
                         "outcome_status": dict(Counter(outcomes.get(k, {}).get("status", "absent") for k in planned)),
                         "eligible_routes": route_counts([predictions[k] for k in eligible]),
                         "paired_routes": route_counts([predictions[k] for k in paired])}
    result = {"states": states, "passes": False, "main_track_signal": False}
    if any(len(ids) < 5 for ids in groups.values()) or not enough({s: r["paired"] for s, r in states.items()}):
        return {**result, "status": "insufficient_joint_support"}

    rng = np.random.default_rng(731)
    draws = {name: [] for name in BASELINES}
    for state, ids in groups.items():
        errors = {p: np.array([abs(outcomes[k]["yield"] - predictions[k][p]) for k in ids]) for p in POLICIES}
        errors["oracle"] = np.minimum(errors["anchor"], errors["always_fuse"])
        states[state]["mae"] = {name: float(e.mean()) for name, e in errors.items()}
        sample = rng.integers(len(ids), size=(2000, len(ids)))
        gains = {name: errors[name] - errors["override"] for name in BASELINES}
        states[state]["gains"] = {name: float(g.mean()) for name, g in gains.items()}
        for name, gain in gains.items():
            draws[name].append(gain[sample].mean(axis=1))

    macro = {p: mean(row["mae"][p] for row in states.values()) for p in (*POLICIES, "oracle")}
    gains = {name: macro[name] - macro["override"] for name in BASELINES}
    intervals = {name: np.quantile(np.mean(draw, axis=0), [.025, .975]).tolist() for name, draw in draws.items()}
    wins = sum(all(g > 0 for g in row["gains"].values()) for row in states.values())
    passes = wins >= 4 and all(gains[name] >= .5 and intervals[name][0] > 0 for name in BASELINES)
    return {**result, "status": "scored", "macro": macro, "gains": gains, "intervals": intervals,
            "joint_state_wins": wins, "passes": passes,
            "main_track_signal": passes and macro["override"] < macro["blend"],
            "agrees_with_mao_on_all_eligible": all(r["eligible_routes"]["overrides"] == 0 for r in states.values()),
            "agrees_with_mao_on_all_scored": all(r["paired_routes"]["overrides"] == 0 for r in states.values())}


def score(keys):
    if pixel_summary(keys)["status"] != "qualified":
        raise ValueError("pixel support gate is closed")
    lock = history.read(LOCK)
    if {name: lock[name] for name in ("model", "predictions")} != lock_hashes():
        raise ValueError("fresh prediction lock changed")
    model = history.read(MODEL)
    if (model["keys"] != keys or model["expert_pair"] != history.read(OUT / "registration.json")["expert_pair"]
            or any(history.DIGEST(history.ROOT / name) != sha for name, sha in model["files"].items())):
        raise ValueError("registered analytic inputs changed after prediction lock")
    predictions = history.read(PREDICTIONS)
    if (set(predictions) != {f"2024:{key}" for key in keys}
            or any(row["state"] != STATES[key[5:7]] for key, row in predictions.items())
            or not enough(Counter(r["state"] for r in predictions.values() if r["imagery_status"] == "eligible"))):
        raise ValueError("prediction IDs or support differ from the frozen cohort")
    BASE.prior.STATES.update(STATES)
    BASE.STATES = set(STATES.values())
    BASE.OUT = OUT / "fresh-outcomes"
    BASE.labels_v1.RELEASE = {2024: BASE.labels_v1.RELEASE[2024]}
    BASE.obtain(keys, BASE.inventory(keys))
    outcome_file = BASE.OUT / "outcomes.json"
    outcomes = history.read(outcome_file)["outcomes"]
    if not set(outcomes) <= set(predictions):
        raise ValueError("outcome outside prediction lock")
    result = {**evaluate(predictions, outcomes), "outcomes": history.DIGEST(outcome_file)}
    registered.audit.freeze(RESULT, result)
    print(RESULT.read_text(), end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    stages = {"audit": audit_pixels, "pixel-summary": pixel_summary, "predict": predict, "score": score}
    parser.add_argument("stage", choices=stages)
    args = parser.parse_args()
    keys = sorted(registered.register())
    output = stages[args.stage](keys)
    if output is not None:
        print(output, flush=True)
