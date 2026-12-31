"""Audit the observed loss and feasible oracle headroom of two locked trials."""
from collections import defaultdict
import json
from math import isclose
from statistics import mean

from . import modis_mao_override_trial as latest
from . import modis_yield_history_fresh as earlier
from .modis_fresh_sources import RESERVED, freeze
from .pilot import PRIVATE

OUT = PRIVATE / "modis-mao-headroom-v1"


def rows_from_lock(root, predictions_name, result_name, lock_name, digest_field, state_codes):
    preds_path = root / predictions_name
    truth_path = root / "fresh-outcomes" / "outcomes.json"
    verdict = earlier.read(root / result_name)
    lock = earlier.read(root / lock_name)
    model_path = root / ("history-model-registration.json" if digest_field == "model-registration"
                         else "model-registration.json")
    digest = earlier.DIGEST
    if (verdict["status"] != "scored" or digest(preds_path) != lock["predictions"]
            or digest(model_path) != lock[digest_field] or digest(truth_path) != verdict["outcomes"]):
        raise ValueError("locked study artifacts do not match their receipts")
    predictions = earlier.read(preds_path)
    keys = earlier.read(root / "roster.json")["keys"]
    if (set(predictions) != {f"2024:{key}" for key in keys} or {key[:2] for key in keys} != set(state_codes)
            or any(key[:2] in RESERVED for key in keys)):
        raise ValueError("requested outcomes include a wrong or reserved geography")
    truth = earlier.read(truth_path)["outcomes"]
    if not set(truth) <= set(predictions):
        raise ValueError("outcomes extend beyond the frozen prediction roster")

    states = defaultdict(list)
    for key, outcome in truth.items():
        if outcome["status"] != "observed":
            continue
        p = predictions[key]
        value = outcome["yield"]
        a = p.get("anchor", p.get("weather"))
        b = p["always_fuse"]
        fuses = p.get("mao_fuses", p.get("mao_uses_fusion"))
        support = p.get("admitted_states", p.get("admitted_source_states"))
        eligible = p["imagery_status"] == "eligible"
        if p["state"] != state_codes[key[5:7]] or p["mao"] != (b if fuses else a) or (not eligible and a != b):
            raise ValueError("matched expert or state mismatch")
        loss = abs(value - p["mao"])
        gain = loss - min(abs(value - a), abs(value - b))
        states[p["state"]].append({
            "key": key, "truth": value, "anchor": a, "canopy": b, "eligible": eligible, "mao_fuses": fuses,
            "support_states": support, "mao_loss": loss, "oracle_gain": gain,
            "interpolation_oracle_gain": loss - max(0., min(a, b) - value, value - max(a, b)),
            "override_margin": p.get("override_margin"), "mao_p_fuse": p.get("mao_p_fuse"),
            "overridden": "override_fuses" in p and fuses != p["override_fuses"],
            "realized_gain": loss - abs(value - p["override"]) if "override" in p else None,
        })

    for state, cases in states.items():
        if (not isclose(mean(row["mao_loss"] for row in cases), verdict["states"][state]["mae"]["mao"])
                or not isclose(mean(row["mao_loss"] - row["oracle_gain"] for row in cases),
                               verdict["states"][state]["mae"]["oracle"])):
            raise ValueError("audit does not reproduce the registered loss")
    return states, {"predictions": digest(preds_path), "outcomes": digest(truth_path), "result": digest(root / result_name)}


def summarize(states):
    ceilings = {
        "binary": lambda r: r["eligible"],
        "support_only": lambda r: r["support_states"] >= 4 and r["eligible"],
        "add_imagery_only": lambda r: not r["mao_fuses"] and r["eligible"],
        "supported_add_imagery_only": lambda r: r["support_states"] >= 4 and not r["mao_fuses"] and r["eligible"],
        "executed_overrides_only": lambda r: r["overridden"],
    }
    per_state = {}
    for state, cases in sorted(states.items()):
        per_state[state] = {
            "observed": len(cases), "paired": sum(r["eligible"] for r in cases),
            "supported": sum(r["eligible"] and r["support_states"] >= 4 for r in cases),
            "oracle_correctable_count": sum(r["oracle_gain"] > 0 for r in cases),
            "ceilings": {name: mean(r["oracle_gain"] if admit(r) else 0 for r in cases)
                         for name, admit in ceilings.items()},
            "interpolation_ceiling": mean(r["interpolation_oracle_gain"] for r in cases),
            "realized_gain": (mean(r["realized_gain"] for r in cases)
                              if cases[0]["realized_gain"] is not None else None),
            "overrides": [r for r in cases if r["overridden"]],
        }
    macro = {key: mean(r["ceilings"][key] for r in per_state.values()) for key in ceilings}
    state_counts = {key: sum(r["ceilings"][key] > 0 for r in per_state.values()) for key in ceilings}
    dropped_state = {s: mean(r["ceilings"]["binary"] for state, r in per_state.items() if state != s)
                     for s in per_state}
    return {"states": per_state, "macro_ceilings": macro, "states_with_headroom": state_counts,
            "interpolation_ceiling": mean(r["interpolation_ceiling"] for r in per_state.values()),
            "binary_ceiling_leave_one_state_out": dropped_state}


def main():
    cohorts = {
        "four_states": (earlier.OUT, "history-predictions.json", "history-results.json",
                        "history-score-lock.json", "model-registration", earlier.fresh.STATES),
        "six_states": (latest.OUT, "predictions.json", "results.json", "score-lock.json", "model", latest.STATES),
    }
    report = {}
    for name, inputs in cohorts.items():
        rows, hashes = rows_from_lock(*inputs)
        report[name] = {**summarize(rows), "source_hashes": hashes}
    freeze(OUT / "results.json", report)
    print(json.dumps({name: {k: v for k, v in r.items() if k not in ("states", "source_hashes")}
                      for name, r in report.items()}, sort_keys=True))


if __name__ == "__main__":
    main()
