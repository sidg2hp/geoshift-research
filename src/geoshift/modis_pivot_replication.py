"""Freeze and start the geography-disjoint, multi-year imagery-value replication."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from scipy.optimize import linear_sum_assignment

from . import modis_established_inputs as inputs
from . import modis_extended_inputs as source_inputs
from . import modis_extended_pixels as source_pixels
from . import modis_mao_override_preregister as six_state
from . import modis_pivot_weather as weather
from . import modis_yield_history_fresh as previous
from .modis_cog_transport import ModisRanges
from .modis_fresh_sources import CAP, RESERVED, freeze, pixels
from .pilot import PRIVATE

ROOT = previous.ROOT
OUT = PRIVATE / "modis-pivot-replication-v1"
PLAN = ROOT / "docs/PIVOT_IMAGERY_VALUE_PREREGISTRATION.md"
TARGET_STATES = {**previous.fresh.STATES, **six_state.STATES}
SOURCE_STATES = {"19": "IA", "27": "MN", "29": "MO", "39": "OH", "46": "SD", "55": "WI"}
SRC_YEARS = (2022, 2023)
TEST_YEARS = (2024, 2025)
META = inputs.metadata
read = previous.read
digest = previous.DIGEST


def register():
    source_file = source_inputs.OUT / "registration.json"
    target_paths = [previous.OUT / "roster.json", six_state.OUT / "roster.json"]
    source_keys = set(read(source_file)["keys"])
    target_keys = {key for path in target_paths for key in read(path)["keys"]}
    if (len(source_keys) != 108 or len(target_keys) != 120 or source_keys & target_keys
            or {key[:2] for key in source_keys} != set(SOURCE_STATES)
            or {key[:2] for key in target_keys} != set(TARGET_STATES)
            or (SOURCE_STATES.keys() | TARGET_STATES.keys()) & RESERVED
            or SOURCE_STATES.keys() & TARGET_STATES.keys()):
        raise ValueError("invalid roster geography or reserve overlap")
    archive = previous.history_assets()
    prior_pixels = [source_pixels.OUT / f"{year}.json" for year in SRC_YEARS]
    prior_pixels.extend(root / state / "2024.json"
                        for codes, root in ((previous.fresh.STATES, previous.OUT), (six_state.STATES, six_state.OUT))
                        for state in codes.values())
    prior_contracts = [source_pixels.OUT / "registration.json",
                       source_inputs.OUT / "timing.json",
                       *(p.with_name("registration.json") for p in prior_pixels[2:]),
                       previous.OUT / "timing.json", six_state.OUT / "timing.json"]
    files = [PLAN, Path(__file__), Path(weather.__file__), Path(inputs.__file__),
             Path(META.__file__), Path(pixels.__file__), META.CENSUS, source_file, *target_paths,
             *archive, *prior_pixels, *prior_contracts]
    path = OUT / "registration.json"
    frozen_at = (read(path)["frozen_at_ist"] if path.exists()
                 else datetime.now(ZoneInfo("Asia/Kolkata")).isoformat())
    lock = {"frozen_at_ist": frozen_at, "source_keys": sorted(source_keys), "target_keys": sorted(target_keys),
            "source_years": list(SRC_YEARS), "target_years": list(TEST_YEARS), "reserve": sorted(RESERVED),
            "files": {str(p.relative_to(ROOT)): digest(p) for p in files}}
    freeze(path, lock)
    print(f"Frozen {len(source_keys)} source counties and {len(target_keys)} target counties", flush=True)
    return source_keys, target_keys


def operational_weather(source, target):
    _, geo = inputs.boundaries(source | target)
    year_keys = {**dict.fromkeys(SRC_YEARS, source), **dict.fromkeys(TEST_YEARS, target)}
    weather.run_weather(OUT, year_keys, geo, META.SUN)


def timing_2025(_source, target):
    inputs.OUT, inputs.YEARS = OUT, (2025,)
    META.STATES.update(TARGET_STATES)
    inputs.timing(target)


def audit_state(target, state):
    year = 2025
    keys = {k for k in target if TARGET_STATES[k[:2]] == state}
    _, geo = inputs.boundaries(keys)
    timing = OUT / "timing.json"
    summary = read(timing)
    if summary["registration"] != digest(OUT / "registration.json"):
        raise ValueError("2025 timing is not bound to the pivot roster")
    plans = {key: summary["plan"][str(year)][key] for key in keys}
    items, catalogs, receipts, headers = {}, {}, {}, {}
    for doy in META.DOYS:
        month_day = date(year, 1, 1) + timedelta(days=doy - 1)
        path = OUT / f"catalog-{month_day}.json"
        catalogs[str(month_day)] = digest(path)
        items.update({v[0]["id"]: v[0] for v in META.selected_items(read(path), month_day).values()})
    for row in plans.values():
        if row["status"] == "timing_ready":
            for href in row["assets"]:
                path = OUT / "headers" / (sha256(href.encode()).hexdigest() + ".json")
                receipt = read(path)
                if (receipt["href"] != href
                        or datetime.fromisoformat(receipt["modified_utc"]) >= datetime(year, 7, 25, tzinfo=timezone.utc)):
                    raise ValueError("2025 pixel audit would access an unverified version")
                receipts[href], headers[href] = receipt, digest(path)
    folder = OUT / state
    contract = {"county_keys": sorted(keys), "year": year, "max_range_bytes_per_year": CAP,
                "timing": digest(timing), "headers": headers, "catalogs": catalogs,
                "code": digest(Path(pixels.__file__)), "protocol": digest(PLAN)}
    freeze(folder / "registration.json", contract)
    pixels.OUT = folder
    pixels.ScanProxy = lambda budget, pin_objects: ModisRanges(budget)
    pixels.audit_year(year, contract, geo, {year: (items, plans)}, receipts)


def pixels_2025(_source, target):
    with ProcessPoolExecutor(max_workers=5) as pool:
        jobs = {state: pool.submit(audit_state, target, state) for state in TARGET_STATES.values()}
        for state, job in jobs.items():
            job.result()
            print(f"Finished 2025 pixel QA for {state}", flush=True)


def load_pixel_year(path, expected, year):
    summary = read(path)
    if (summary["registration"] != digest(path.with_name("registration.json"))
            or set(summary["results"]) != expected or summary["year"] != year):
        raise ValueError("reused pixel receipt is incomplete or differs from its registered cohort")
    return summary["results"]


def pair_assignments(rows):
    groups = defaultdict(list)
    for row in sorted(rows, key=lambda r: r["id"]):
        groups[row["state"], row["year"]].append(row)
    result = {}
    for group in groups.values():
        n = len(group)
        cost = np.full((n, n), np.inf)
        for i, a in enumerate(group):
            for j, b in enumerate(group):
                distance = a["point"].distance(b["point"])
                qa = abs(a["quality"] - b["quality"])
                level = abs(a["history"] - b["history"])
                if i != j and 50_000 <= distance <= 250_000 and qa <= .15 and level <= 35:
                    cost[i, j] = distance + 100_000 * qa + 1_000 * level
        np.fill_diagonal(cost, (n + 1) * 300_001)
        lhs, rhs = linear_sum_assignment(cost)
        result.update({group[i]["id"]: group[j]["id"] for i, j in zip(lhs, rhs) if i != j})
    return result


def match_start(source, target):
    operational = read(OUT / "hrrr-weather.json")["features"]
    _, geo = inputs.boundaries(source | target)
    source_fit = {key for key in source if all(geo[key].distance(geo[t]) >= 40_000 for t in target)}
    levels = previous.study.historical_levels(source_fit | target, previous.history_assets())
    known = {}
    for year in SRC_YEARS:
        known[year] = load_pixel_year(source_pixels.OUT / f"{year}.json", source, year)
    known[2024] = {}
    for codes, folder in ((previous.fresh.STATES, previous.OUT), (six_state.STATES, six_state.OUT)):
        for state in codes.values():
            keys = {k for k in target if codes.get(k[:2]) == state}
            known[2024].update(load_pixel_year(folder / state / "2024.json", keys, 2024))
    counts, donors, files, incomplete = {}, {}, [], []
    for year in (*SRC_YEARS, *TEST_YEARS):
        if year == 2025:
            known[2025] = {}
            for state in TARGET_STATES.values():
                path = OUT / state / "2025.json"
                if not path.exists():
                    incomplete.append(state)
                    continue
                keys = {k for k in target if TARGET_STATES[k[:2]] == state}
                if set(read(path)["results"]) != keys:
                    incomplete.append(state)
                    continue
                files.extend((path, path.with_name("registration.json")))
                known[2025].update(load_pixel_year(path, keys, year))
        covariates = []
        counts[year] = defaultdict(Counter)
        keys, states = (source_fit, SOURCE_STATES) if year in SRC_YEARS else (target, TARGET_STATES)
        for key in sorted(keys):
            state = states[key[:2]]
            row = known[year].get(key)
            identity = f"{year}:{key}"
            count = counts[year][state]
            count["planned"] += 1
            count["weather_verified"] += identity in operational
            count["history_available"] += key in levels
            if row is None:
                count["pixel_pending"] += 1
            else:
                count[row["status"]] += 1
                if row["status"] == "eligible" and identity in operational and key in levels:
                    covariates.append({"id": identity, "state": state, "year": year,
                                       "point": geo[key].representative_point(), "history": levels[key],
                                       "quality": row["support"]["fraction"]})
        donors[year] = pair_assignments(covariates)
        for identity in donors[year]:
            counts[year][states[identity[5:7]]]["matched"] += 1
    path = OUT / ("match-start-incomplete.json" if incomplete else "match-lock.json")
    freeze(path, {"registration": digest(OUT / "registration.json"),
                  "weather": digest(OUT / "hrrr-weather.json"), "pixel_receipts": {str(p.relative_to(ROOT)): digest(p) for p in files},
                  "source_after_embargo": sorted(source_fit), "counts": {str(y): r for y, r in counts.items()},
                  "donors": {str(y): r for y, r in donors.items()},
                  "incomplete_2025_states": sorted(incomplete)})
    for year, states in counts.items():
        print(year, sum(x["matched"] for x in states.values()), "matched;",
              sum(x["matched"] >= 3 for x in states.values()), "states with at least three", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    stages = {"weather": operational_weather, "timing-2025": timing_2025,
              "pixels-2025": pixels_2025, "match-start": match_start}
    parser.add_argument("stage", choices=("register", *stages))
    args = parser.parse_args()
    rosters = register()
    if args.stage in stages:
        stages[args.stage](*rosters)
