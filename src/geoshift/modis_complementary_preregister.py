"""Freeze the next held-state roster without opening its outcomes."""
import argparse
from collections import Counter
import json
from pathlib import Path

from . import modis_complementary_experts as study
from . import modis_established_inputs as inputs
from . import modis_established_roster as roster
from . import modis_fresh_sources as previous
from . import modis_panel_preflight as metadata
from . import modis_weather_anchor as weather
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-complementary-fresh-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/COMPLEMENTARY_EXPERTS_FRESH_PREREGISTRATION.md"
STATES = {"28": "MS", "36": "NY", "37": "NC", "48": "TX"}
RESERVE = previous.RESERVED


def freeze_roster():
    histories = [roster.OUT / f"{year}.json" for year in roster.HISTORY]
    previous_keys = [previous.OUT / "roster.json",
                     PRIVATE / "modis-panel-preflight-v1/registration.json",
                     PRIVATE / "modis-extended-inputs-v2/registration.json"]
    avoid = set()
    for path in previous_keys:
        record = json.loads(path.read_bytes())
        avoid.update(key[:2] for key in record.get("keys", record.get("counties", [])))
    avoid.update({"17", "31"})
    if set(STATES) & (RESERVE | avoid):
        raise ValueError("fresh development or reserved geography overlap")
    files = [PLAN, Path(__file__), Path(roster.__file__), Path(inputs.__file__), metadata.CENSUS,
             study.PLAN, *histories, *previous_keys]
    contract = {"hashes": {str(p.relative_to(PLAN.parents[1])): study.base.prior.digest(p) for p in files},
                "test_states": STATES, "reserved": sorted(RESERVE), "year": 2024}
    previous.freeze(OUT / "registration.json", contract)
    roster.DEV = set(STATES.values())
    roster.STATES = {**roster.STATES, **STATES}
    counts = Counter(k for y in roster.HISTORY for k, qualifies in roster.history(y).items() if qualifies)
    selected = roster.select({k for k, n in counts.items() if n >= 2})
    if set(selected) != set(STATES.values()) or any(len(r["selected"]) < 10 for r in selected.values()):
        raise ValueError("insufficient prespecified state support")
    keys = sorted(key for r in selected.values() for key in r["selected"])
    if len(set(keys)) != len(keys) or {k[:2] for k in keys} != set(STATES):
        raise ValueError("selected roster identity changed")
    previous.freeze(OUT / "roster.json", {"states": selected, "keys": keys})
    print("Registered fresh cohort", {state: len(x["selected"]) for state, x in selected.items()}, flush=True)
    return set(keys)


def qualify(keys):
    metadata.STATES.update(STATES)
    inputs.OUT, inputs.YEARS = OUT, (2024,)
    weather.YEARS = (2024,)
    inputs.timing(keys)
    inputs.weather(keys)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qualify", action="store_true")
    args = parser.parse_args()
    keys = freeze_roster()
    if args.qualify:
        qualify(keys)
