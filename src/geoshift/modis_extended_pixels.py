"""Run the registered native-pixel audit on the 108-county development roster."""
import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path

from . import modis_cog_transport, modis_pixel_panel as panel
from .modis_established_inputs import boundaries
from .modis_extended_inputs import ADDED, OUT as INPUTS
from .modis_panel_preflight import DOYS, STATES, selected_items
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-extended-pixels-v2"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_EXTENDED_PIXEL_PANEL.md"
CAP = 256 * 1024**2
YEARS = (2022, 2023, 2024)


def design():
    timing = INPUTS / "timing.json"
    snapshot = json.loads(timing.read_text())
    weather_path = INPUTS / "weather.json"
    weather = json.loads(weather_path.read_text())
    keys = set(snapshot["plan"]["2022"])
    if (not snapshot["gate"] or len(keys) != 108 or weather["missing"]
            or set(weather["county_years"]) != {f"{year}:{key}" for year in YEARS for key in keys}):
        raise ValueError("extended source inputs did not pass")
    _, counties = boundaries(keys)
    all_years, catalogs, receipts, hashes = {}, {}, {}, {}
    for year in YEARS:
        rows = snapshot["plan"][str(year)]
        if set(rows) != keys:
            raise ValueError("extended county-year roster changed")
        items = {}
        for doy in DOYS:
            start = date(year, 1, 1) + timedelta(days=doy - 1)
            path = INPUTS / f"catalog-{start}.json"
            catalogs[str(start)] = panel.digest(path)
            items.update({value[0]["id"]: value[0] for value in selected_items(json.loads(path.read_bytes()), start).values()})
        for row in rows.values():
            if row["status"] != "timing_ready":
                continue
            for href in row["assets"]:
                path = INPUTS / "headers" / (sha256(href.encode()).hexdigest() + ".json")
                header = json.loads(path.read_bytes())
                if header["href"] != href or header["modified_utc"] >= f"{year}-07-25T00:00:00+00:00":
                    raise ValueError("extended archive receipt identity or date drift")
                receipts[href] = header
                hashes[href] = panel.digest(path)
        all_years[year] = (items, rows)
    contract = {"protocol": panel.digest(PLAN), "code": panel.digest(Path(__file__)),
                "transport": panel.digest(Path(modis_cog_transport.__file__)),
                "pixel_algorithm": panel.digest(Path(panel.__file__)),
                "timing": panel.digest(timing), "weather": panel.digest(weather_path),
                "county_keys": sorted(keys), "catalogs": catalogs, "headers": hashes,
                "years": list(YEARS), "max_range_bytes_per_year": CAP}
    return contract, counties, all_years, receipts


def summarize(contract):
    seasons, tiles = {}, set()
    for year in YEARS:
        path = OUT / f"{year}.json"
        completed = json.loads(path.read_bytes())
        if (completed["registration"] != panel.digest(OUT / "registration.json")
                or set(completed["results"]) != set(contract["county_keys"])):
            raise ValueError("extended pixel results still incomplete")
        grouped = defaultdict(Counter)
        for key, row in completed["results"].items():
            grouped[STATES[key[:2]]][row["status"]] += 1
            if row["status"] == "eligible":
                tiles.update(row["support"]["tiles"])
        seasons[year] = {"by_state": dict(grouped), "reserved_bytes": completed["reserved_bytes"]}
    gate = len(tiles) >= 4 and all(counts["eligible"] >= 12 for result in seasons.values() for counts in result["by_state"].values())
    result = {"seasons": seasons, "tiles": sorted(tiles), "gate": gate}
    write_private_json(OUT / "summary.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("register", "audit", "summarize"))
    parser.add_argument("--year", type=int, choices=YEARS)
    args = parser.parse_args()
    STATES.update(ADDED)
    contract, counties, by_year, receipts = design()
    path = OUT / "registration.json"
    if args.operation == "register" and not path.exists():
        write_private_json(path, contract)
    if json.loads(path.read_bytes()) != contract:
        raise ValueError("extended pixel audit registration changed")
    panel.OUT = OUT
    panel.ScanProxy = lambda budget, pin_objects: modis_cog_transport.ModisRanges(budget)
    if args.operation == "audit":
        if args.year is None:
            parser.error("audit needs a registered year")
        panel.audit_year(args.year, contract, counties, by_year, receipts)
    elif args.operation == "summarize":
        summarize(contract)


if __name__ == "__main__":
    main()
