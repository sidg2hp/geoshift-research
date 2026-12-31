"""Outcome-free source qualification for the fresh held-state router trial."""
import argparse
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path

from . import modis_established_inputs as inputs
from . import modis_established_roster as roster
from . import modis_panel_preflight as metadata
from . import modis_pixel_panel as pixels
from . import modis_weather_anchor as weather
from .modis_cog_transport import ModisRanges
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-fresh-router-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/FRESH_GEOGRAPHY_ROUTER_PROTOCOL.md"
FRESH = {"05": "AR", "38": "ND", "42": "PA", "47": "TN"}
RESERVED = {"18", "20", "21", "26"}
YEAR = 2024
CAP = 48 * 1024**2


def freeze(path, contract):
    if not path.exists():
        write_private_json(path, contract)
    if json.loads(path.read_bytes()) != contract:
        raise ValueError("fresh study registration changed")


def roster_keys():
    historical = [roster.OUT / f"{y}.json" for y in roster.HISTORY]
    prior = [PRIVATE / "modis-extended-inputs-v2/registration.json",
             PRIVATE / "modis-panel-preflight-v1/registration.json",
             PRIVATE / "modis-attrition-evaluation-v1/registration.json",
             PRIVATE / "cropnet-v1/registration.json"]
    contract = {"protocol": pixels.digest(PLAN), "source": pixels.digest(Path(__file__)),
                "census": pixels.digest(metadata.CENSUS), "test_states": FRESH, "reserve": sorted(RESERVED),
                "history": {str(p): pixels.digest(p) for p in historical},
                "previous": {str(p): pixels.digest(p) for p in prior}}
    freeze(OUT / "registration.json", contract)
    excluded = set()
    for path in prior:
        record = json.loads(path.read_bytes())
        excluded.update(record.get("keys", record.get("counties", [])))
    touched = {key[:2] for key in excluded} | {"17", "31"}
    if set(FRESH) & (RESERVED | touched):
        raise ValueError("fresh states overlap known development or reserves")
    roster.STATES = {**roster.STATES, **FRESH}
    roster.DEV = set(FRESH.values())
    counts = Counter(k for y in roster.HISTORY for k, yes in roster.history(y).items() if yes)
    choices = roster.select({k for k, n in counts.items() if n >= 2 and k not in excluded})
    if any(len(arm["selected"]) < 12 for arm in choices.values()):
        raise ValueError("registered fresh state lacks geographic roster support")
    keys = sorted(key for arm in choices.values() for key in arm["selected"])
    freeze(OUT / "roster.json", {"keys": keys, "states": choices})
    return keys


def ready(keys):
    metadata.STATES.update(FRESH)
    inputs.OUT, inputs.YEARS = OUT, (YEAR,)
    weather.YEARS = (YEAR,)
    inputs.timing(keys)
    inputs.weather(keys)


def audit(keys, state):
    metadata.STATES.update(FRESH)
    subgroup = {key for key in keys if FRESH[key[:2]] == state}
    _, projected = inputs.boundaries(subgroup)
    timing = OUT / "timing.json"
    choices = json.loads(timing.read_bytes())["plan"][str(YEAR)]
    choices = {key: choices[key] for key in subgroup}
    items = {}
    catalogs = {}
    for doy in metadata.DOYS:
        start = date(YEAR, 1, 1) + timedelta(days=doy - 1)
        catalog = OUT / f"catalog-{start}.json"
        catalogs[str(start)] = pixels.digest(catalog)
        items.update({a[0]["id"]: a[0] for a in metadata.selected_items(json.loads(catalog.read_bytes()), start).values()})
    receipts, digests = {}, {}
    for row in choices.values():
        if row["status"] != "timing_ready":
            continue
        for href in row["assets"]:
            path = OUT / "headers" / (sha256(href.encode()).hexdigest() + ".json")
            header = json.loads(path.read_bytes())
            if header["href"] != href or header["modified_utc"] >= "2024-07-25T00:00:00+00:00":
                raise ValueError("invalid registered test archive version")
            receipts[href] = header
            digests[href] = pixels.digest(path)
    folder = OUT / state
    contract = {"county_keys": sorted(subgroup), "max_range_bytes_per_year": CAP, "timing": pixels.digest(timing),
                "headers": digests, "catalogs": catalogs,
                "code": pixels.digest(Path(pixels.__file__)), "protocol": pixels.digest(PLAN)}
    freeze(folder / "registration.json", contract)
    pixels.OUT = folder
    pixels.ScanProxy = lambda budget, pin_objects: ModisRanges(budget)
    pixels.audit_year(YEAR, contract, projected, {YEAR: (items, choices)}, receipts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("ready", "audit"))
    parser.add_argument("--state", choices=FRESH.values())
    args = parser.parse_args()
    keys = roster_keys()
    if args.operation == "ready":
        ready(set(keys))
    else:
        if args.state is None:
            parser.error("audit requires --state")
        audit(keys, args.state)


if __name__ == "__main__":
    main()
