"""Audit the fixed day-161 follow-up without accessing new outcomes."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sys

import numpy as np
from affine import Affine

from . import modis_pivot_alternative as study

p, native, freeze, OUT = study.p, study.native, study.freeze, study.OUT


def audit_state(folder, year, code, state, plans):
    cutoff = datetime(year, 7, 25, tzinfo=timezone.utc)
    items, files, headers = {}, [], {}
    if year == 2025:
        sys.path.insert(0, str(native.recovery.OUT / "hdf4-python"))
        from pyhdf.SD import SD, SDC
    for doy in study.DAYS:
        start = date(year, 1, 1) + timedelta(days=doy - 1)
        path = folder / f"catalog-{start}.json"
        files.append(path)
        items.update({v[0]["id"]: v[0] for v in p.META.selected_items(p.read(path), start).values()})
    _, geometry = p.inputs.boundaries(set(plans))
    handles = {}
    try:
        for row in plans.values():
            if row["status"] != "timing_ready":
                continue
            n = len(row["tiles"])
            for href in (row["assets"][:n * len(p.META.LAYERS)] if year == 2025 else row["assets"]):
                if href in headers:
                    continue
                path = folder / "headers" / f"{p.sha256(href.encode()).hexdigest()}.json"
                receipt = p.read(path)
                if receipt["href"] != href or datetime.fromisoformat(receipt["modified_utc"]) >= cutoff:
                    raise ValueError("pixel access would use a late or different archive object")
                headers[href] = receipt
                files.append(path)
            if year == 2025:
                for name in row["items"][n:]:
                    if name not in handles:
                        download = native.earth.OUT / f"{name}.hdf"
                        receipt = native.earth.OUT / f"{name}.receipt.json"
                        handle = SD(str(download), SDC.READ)
                        handles[name] = handle
                        native.check_hdf(handle, name, Affine(*items[name]["properties"]["proj:transform"][:6]))
                        files.append(receipt)

        previous_window = None

        def observation(item, county, crs, proxy, token, receipts):
            nonlocal previous_window
            name = item["id"]
            if year == 2025 and name in handles:
                late = native.native_observations(handles[name], item, county)
                if (previous_window is None or previous_window[0] != name.split(".")[2]
                        or previous_window[1] is not county or not np.array_equal(previous_window[2][0], late[0])
                        or not previous_window[2][4].almost_equals(late[4], precision=1e-6)):
                    raise ValueError("early and late county windows are not aligned")
                return (*late[:4], previous_window[2][4])
            result = native.EARLY(item, county, crs, proxy, token, receipts)
            previous_window = (name.split(".")[2], county, result)
            return result

        p.pixels.OUT = folder / str(year) / state
        p.pixels.observations = observation
        p.pixels.ScanProxy = lambda budget, pin_objects: p.ModisRanges(budget)
        paths = (Path(__file__), Path(native.__file__), Path(p.pixels.__file__), folder / "timing.json",
                 OUT / "registration.json", *files)
        lock = {"files": {str(f.relative_to(p.ROOT)): p.digest(f) for f in paths},
                "county_keys": sorted(plans), "max_range_bytes_per_year": p.CAP}
        freeze(p.pixels.OUT / "registration.json", lock)
        p.pixels.audit_year(year, lock, geometry, {year: (items, plans)}, headers)
        result = p.load_pixel_year(p.pixels.OUT / f"{year}.json", set(plans), year)
        return {"count": len(plans), "statuses": dict(Counter(r["status"] for r in result.values()))}
    finally:
        p.pixels.observations = native.EARLY
        for handle in handles.values():
            handle.end()


def audit(which, source, target):
    folder = OUT / which
    timing = p.read(folder / "timing.json")
    if timing["registration"] != p.digest(OUT / "registration.json"):
        raise ValueError("archive plan differs from the follow-up registration")
    states, keys = (p.TARGET_STATES, target) if which == "target" else (p.SOURCE_STATES, source)
    if which == "target":
        for name, record in native.earth.inventory().items():
            file = native.earth.OUT / f"{name}.hdf"
            if native.earth.validate(file, name, record) != p.read(file.with_suffix(".receipt.json")):
                raise ValueError("previously verified original file changed")
    jobs, result = {}, {}
    with ProcessPoolExecutor(max_workers=5) as pool:
        for year, plans in timing["plans"].items():
            if set(plans) != keys:
                raise ValueError("unexpected counties in audit plan")
            for code, state in states.items():
                jobs[f"{year}:{state}"] = pool.submit(audit_state, folder, int(year), code, state,
                                                     {k: r for k, r in plans.items() if k[:2] == code})
        for name, job in jobs.items():
            result[name] = job.result()
            print(name, result[name], flush=True)
    freeze(folder / "pixel-summary.json", result)


def matching(which, source, target):
    folder = OUT / which
    if not (folder / "pixel-summary.json").exists():
        raise ValueError("pixel QA must finish before matching")
    states, keys, years = (p.TARGET_STATES, target, (2025,)) if which == "target" else (p.SOURCE_STATES, source, p.SRC_YEARS)
    _, geo = p.inputs.boundaries(source | target)
    allowed = keys if which == "target" else {k for k in keys if all(geo[k].distance(geo[t]) >= 40_000 for t in target)}
    history_paths = p.previous.history_assets()
    history = p.previous.study.historical_levels(allowed, history_paths)
    weather_path = p.OUT / "hrrr-weather.json"
    weather = p.read(weather_path)["features"]
    rows, files = [], [Path(__file__), OUT / "registration.json", weather_path, *history_paths]
    for year in years:
        for code, state in states.items():
            group = {k for k in keys if k[:2] == code}
            path = folder / str(year) / state / f"{year}.json"
            files.extend((path, path.with_name("registration.json")))
            for key, row in p.load_pixel_year(path, group, year).items():
                name = f"{year}:{key}"
                if row["status"] == "eligible" and key in history and name in weather:
                    rows.append({"id": name, "state": state, "year": year, "history": history[key],
                                 "point": geo[key].representative_point(), "quality": row["support"]["fraction"]})
    donors = p.pair_assignments(rows)
    counts = dict.fromkeys(states.values(), 0)
    for key in donors:
        counts[states[key[5:7]]] += 1
    if which == "target":
        gate = len(donors) >= 30 and sum(k >= 3 for k in counts.values()) >= 6
        training = []
    else:
        path = p.previous.study.first.attr.OUT / "outcomes.json"
        files.append(path)
        labels = p.read(path)["outcomes"]
        cutoff = datetime(2024, 7, 25, tzinfo=timezone.utc)
        training = sorted(k for k in donors if labels.get(k, {}).get("status") == "observed"
                          and datetime.fromisoformat(labels[k]["first_release"]) < cutoff)
        gate = len(training) >= 40 and len({k[5:7] for k in training}) >= 4
    freeze(folder / "match-lock.json", {"files": {str(f.relative_to(p.ROOT)): p.digest(f) for f in files},
                                        "support_gate": gate, "donors": donors,
                                        "state_matches": counts, "source_training": training})
    print(which, "matched", len(donors), counts, "support gate", gate, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("audit", "match"))
    cli.add_argument("cohort", choices=("target", "source"))
    args = cli.parse_args()
    function = audit if args.stage == "audit" else matching
    function(args.cohort, *study.register())
