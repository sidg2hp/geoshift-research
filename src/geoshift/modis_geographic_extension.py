"""Extend the development-only dated crop roster to fresh Iowa and Ohio counties."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from . import modis_established_roster as base
from .modis_county_support import OUT as PILOT
from .modis_established_inputs import OUT as INPUTS
from .modis_panel_preflight import OUT as PREVIOUS
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-geographic-extension-v2"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_GEOGRAPHIC_EXTENSION.md"
CROP = PRIVATE / "cropnet-v1-recovery"
ADDED = {"19": "IA", "39": "OH"}


def main():
    previous = base.OUT / "results.json"
    timing = INPUTS / "timing.json"
    roster = json.loads(previous.read_text())
    if roster["status"] != "frozen" or json.loads(timing.read_text())["gate"]:
        raise ValueError("extension requires the verified narrow timing footprint")
    reference = [p for state in ADDED.values() for p in sorted(CROP.glob(f"{state}-*.json"))]
    if len(reference) != 4:
        raise ValueError("prior CropNet county exposure inventory incomplete")
    excluded = {row["fips"] for path in reference for row in json.loads(path.read_text())["rows"]}
    for p in (PILOT / "registration.json", PREVIOUS / "registration.json"):
        excluded.update(json.loads(p.read_text())["counties"])
    excluded.update(key for entry in roster["by_state"].values() for key in entry["selected"])
    contract = {"protocol": base.digest(PLAN), "code": base.digest(Path(__file__)),
                "baseline": base.digest(previous), "timing": base.digest(timing),
                "past_cropnet": {p.name: base.digest(p) for p in reference}, "states": ADDED,
                "source_code": base.digest(Path(base.__file__))}
    registration = OUT / "registration.json"
    if not registration.exists():
        write_private_json(registration, contract)
    if json.loads(registration.read_text()) != contract:
        raise ValueError("frozen geographic extension registration changed")
    base.STATES = {**base.STATES, **ADDED}
    base.DEV = set(ADDED.values())
    with ThreadPoolExecutor(max_workers=3) as pool:
        past = list(pool.map(base.history, base.HISTORY))
    marks = Counter(key for snapshot in past for key, qualifies in snapshot.items() if qualifies)
    candidates = {key for key, n in marks.items() if n >= 2 and key not in excluded}
    additional = base.select(candidates)
    count = sum(len(entry["selected"]) for entry in additional.values())
    write_private_json(OUT / "results.json", {"registered": base.digest(registration),
                       "status": "frozen" if count == 36 else "insufficient_added_counties",
                       "by_state": {**roster["by_state"], **additional}, "added": count, "county_count": 72 + count})
    print({state: (row["eligible_counties"], len(row["selected"])) for state, row in additional.items()})


if __name__ == "__main__":
    main()
