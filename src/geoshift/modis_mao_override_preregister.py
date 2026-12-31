"""Freeze disjoint crop geography and method before any new 2024 outcomes."""
import argparse
from collections import Counter
from datetime import datetime
from importlib.metadata import version
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from . import modis_established_inputs as inputs
from . import modis_established_roster as roster
from . import modis_fresh_sources as audit
from . import modis_mao_override as method
from . import modis_yield_history_fresh as previous
from .cropnet_pilot import STATES as CROPNET_STATES
from .pilot import PRIVATE

OUT = PRIVATE / "modis-mao-override-fresh-v1"
ROOT = previous.ROOT
PLAN = ROOT / "docs/MAO_OVERRIDE_FRESH_PREREGISTRATION.md"
STATES = {"01": "AL", "08": "CO", "13": "GA", "22": "LA", "45": "SC", "51": "VA"}
MIN_PRODUCTION = 500_000


def register():
    prior_rosters = [
        PRIVATE / "modis-panel-preflight-v1" / "registration.json",
        PRIVATE / "modis-extended-inputs-v2" / "registration.json",
        audit.OUT / "roster.json",
        previous.OUT / "roster.json",
    ]
    excluded = set(CROPNET_STATES.values()) | audit.RESERVED
    for path in prior_rosters:
        receipt = previous.read(path)
        excluded.update(key[:2] for key in receipt.get("keys", receipt.get("counties", [])))
    if set(STATES) & excluded:
        raise ValueError("target geography overlaps previously used or reserved states")

    history = previous.history_assets()
    assets = [roster.OUT / f"{year}.{ext}" for year in roster.HISTORY for ext in ("json", "csv")]
    evidence = [PLAN, Path(__file__), Path(method.__file__), Path(roster.__file__), Path(inputs.__file__),
                Path(previous.__file__), Path(previous.router.__file__), Path(audit.__file__),
                Path(previous.router.prior_router.__file__), Path(previous.study.__file__),
                Path(previous.study.first.__file__), Path(previous.study.first.attr.__file__),
                Path(previous.BASE.__file__), Path(previous.BASE.labels_v1.__file__),
                previous.study.PLAN, previous.fresh.PLAN, roster.CENSUS, ROOT / "uv.lock",
                previous.OUT / "expert-lock.json", previous.OUT / "history-results.json",
                previous.OUT / "history-score-lock.json", previous.study.OUT / "registration.json",
                *assets, *prior_rosters, *history]
    pair = previous.read(previous.OUT / "expert-lock.json")["selected"]
    if pair != "history_weather:canopy":
        raise ValueError("expert pair changed")

    roster.STATES = STATES.copy()
    roster.DEV = set(STATES.values())
    roster.MIN_PRODUCTION = MIN_PRODUCTION
    counts = Counter(key for year in roster.HISTORY for key, passes in roster.history(year).items() if passes)
    selected = roster.select({key for key, count in counts.items() if count >= 2})
    keys = sorted(k for state in selected.values() for k in state["selected"])
    if (len(keys) != len(set(keys)) or {key[:2] for key in keys} != set(STATES)
            or any(len(state["selected"]) < 8 for state in selected.values())):
        raise ValueError("registered cohort lacks its county floor")

    path = OUT / "registration.json"
    frozen_at = previous.read(path)["frozen_at_ist"] if path.exists() else datetime.now(ZoneInfo("Asia/Kolkata")).isoformat()
    registration = {"frozen_at_ist": frozen_at, "year": 2024, "states": STATES, "excluded": sorted(excluded),
                    "reserve": sorted(audit.RESERVED), "keys": keys, "expert_pair": pair,
                    "files": {str(p.relative_to(ROOT)): previous.DIGEST(p) for p in evidence},
                    "libraries": {p: version(p) for p in ("numpy", "scipy", "scikit-learn", "catboost")}}
    audit.freeze(path, registration)
    audit.freeze(OUT / "roster.json", {"keys": keys, "states": selected})
    print(json.dumps({"states": {s: len(v["selected"]) for s, v in selected.items()},
                      "count": len(keys), "frozen_at_ist": frozen_at,
                      "registration_sha256": previous.DIGEST(path)}, sort_keys=True), flush=True)
    return set(keys)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qualify", action="store_true", help="verify weather completeness and archive timing only")
    args = parser.parse_args()
    keys = register()
    if args.qualify:
        audit.OUT, audit.FRESH = OUT, STATES
        audit.ready(keys)
