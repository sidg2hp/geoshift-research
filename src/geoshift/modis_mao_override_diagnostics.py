"""Audit routing on the already scored history-expert cohort and source folds."""
import argparse
from collections import Counter
import json
from statistics import mean

from . import modis_mao_override as policy
from . import modis_yield_history_fresh as previous
from .modis_fresh_sources import freeze
from .pilot import PRIVATE

OUT = PRIVATE / "modis-mao-override-diagnostics-v1"
BASE = previous.BASE
PAIR = "history_weather:canopy"


def audit():
    keys, pair = previous.qualification()
    if pair != PAIR or previous.read(previous.OUT / "history-score-lock.json") != previous.score_lock():
        raise ValueError("original expert or score lock changed")
    model_registration = previous.read(previous.OUT / "history-model-registration.json")
    if any(previous.DIGEST(previous.ROOT / name) != sha for name, sha in model_registration["files"].items()):
        raise ValueError("registered history model inputs changed")
    outcomes_path = previous.OUT / "fresh-outcomes" / "outcomes.json"
    if previous.DIGEST(outcomes_path) != previous.read(previous.OUT / "history-results.json")["outcomes"]:
        raise ValueError("original outcome receipt changed")

    old = previous.read(previous.OUT / "history-predictions.json")
    outcomes = previous.read(outcomes_path)["outcomes"]
    BASE.prior.STATES.update(previous.fresh.STATES)
    previous.router.OUT = previous.OUT
    previous.audit.FRESH = previous.fresh.STATES
    _, geo = BASE.boundaries(set(keys))
    target, _ = previous.router.test_inputs(keys, geo)
    source, source_geo = previous.router.frozen_source(geo)
    levels = previous.study.historical_levels({r["fips"] for r in source + target}, previous.history_assets())
    source_pairs = previous.inner_pairs(source, source_geo, levels, pair)
    mao = policy.fit_mao(source_pairs)
    by_state, details = {}, {}
    for state in sorted(previous.fresh.STATES.values()):
        rows = []
        for row in target:
            key = row["id"]
            if row["state"] != state or row["image"] is None or outcomes.get(key, {}).get("status") != "observed":
                continue
            prior = old[key]
            a, b = prior["weather"], prior["always_fuse"]
            p = policy.mao_probability(mao, (row, a, b))
            if bool(p > .5) != prior["mao_fuses"]:
                raise ValueError("replayed Mao action differs from locked prediction")
            y = outcomes[key]["yield"]
            item = {"key": key, "anchor": a, "canopy": b, "yield": y, "mao_p_fuse": p,
                    "stability_fuses": prior["stability_fuses"], "mao_fuses": prior["mao_fuses"],
                    "admitted_states": prior["admitted_states"], "stability_margin": prior["margin"],
                    "stability_minus_mao_abs_error": abs(y - prior["stability"]) - abs(y - prior["mao"])}
            rows.append(item)
        by_state[state] = {
            "paired": len(rows),
            "state_admission_counts": dict(Counter(str(r["admitted_states"]) for r in rows)),
            "insufficient_support_advantage_mao": sum(r["stability_minus_mao_abs_error"] for r in rows
                                                      if r["admitted_states"] < 4),
            "supported_advantage_mao": sum(r["stability_minus_mao_abs_error"] for r in rows
                                          if r["admitted_states"] >= 4),
            "disagreements": sum(r["mao_fuses"] != r["stability_fuses"] for r in rows),
        }
        details[state] = rows
    freeze(OUT / "locked-comparison-diagnosis.json", {"summary": by_state, "paired_rows": details})
    print(json.dumps(by_state, sort_keys=True))


def source_check():
    rows, geo = previous.study.first.development_data()
    levels = previous.study.historical_levels({r["fips"] for r in rows}, previous.history_assets())
    reports = {}
    for state in sorted(BASE.STATES):
        source, held = previous.study.first.attr.partitions(rows, geo, state, True)
        inner = previous.inner_pairs(source, geo, levels, PAIR)
        mao = policy.fit_mao(inner)
        model = policy.fit_override(inner)
        anchor, canopy = previous.forecasts(source, held, levels, PAIR)
        errors = {name: [] for name in ("mao", "always_fuse", "override")}
        overrides, inadequate = 0, 0
        for row in held:
            key = row["id"]
            a = anchor[key]
            b = canopy.get(key, a)
            mao_fuses = False
            override_fuses = False
            if key in canopy:
                sample = row, a, b
                mao_fuses = policy.mao_probability(mao, sample) > .5
                override_fuses, admitted, _ = policy.choose(model, sample, mao_fuses)
                inadequate += admitted < 4
            overrides += mao_fuses != override_fuses
            for name, value in (("mao", b if mao_fuses else a), ("always_fuse", b),
                                ("override", b if override_fuses else a)):
                errors[name].append(abs(row["yield"] - value))
        reports[state] = {"mae": {name: mean(values) for name, values in errors.items()},
                          "observed": len(held), "paired": len(canopy), "overrides": overrides,
                          "insufficient_support": inadequate}
    macro = {name: mean(r["mae"][name] for r in reports.values()) for name in errors}
    report = {"states": reports, "macro": macro}
    freeze(OUT / "source-check.json", report)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    stages = {"audit": audit, "source-check": source_check}
    parser.add_argument("stage", choices=stages)
    stages[parser.parse_args().stage]()
