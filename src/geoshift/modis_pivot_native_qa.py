"""Verify original HDF-EOS MOD13Q1 layers and recompute the frozen 2025 QA gate."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
import re
import sys
from types import SimpleNamespace

import numpy as np
from affine import Affine
from rasterio.features import geometry_mask, geometry_window

from . import modis_pivot_earthdata as earth
from . import modis_pivot_replication as p
from . import modis_pivot_source_recovery as recovery
from .modis_fresh_sources import freeze

OUT = recovery.OUT / "native-qa-v2"
LAYERS = (("NDVI", -3000), ("pixel reliability", -1), ("composite day of the year", -1))
SHAPE = (4800, 4800)
EARLY = p.pixels.observations


def native_grid(structure):
    def field(pattern):
        matches = re.findall(pattern, structure, re.MULTILINE)
        if len(matches) != 1:
            raise ValueError("missing or ambiguous MOD13Q1 grid metadata")
        return matches[0]

    if (int(field(r"^\s*XDim\s*=\s*(\d+)\s*$")) != SHAPE[1]
            or int(field(r"^\s*YDim\s*=\s*(\d+)\s*$")) != SHAPE[0]
            or field(r"^\s*Projection\s*=\s*(\w+)\s*$") != "GCTP_SNSOID"):
        raise ValueError("unexpected MOD13Q1 grid shape or projection")
    radius = float(field(r"^\s*ProjParams\s*=\s*\(\s*([^,]+),"))
    if abs(radius - 6371007.181) > .001:
        raise ValueError("unexpected MOD13Q1 sinusoidal radius")
    left, top = map(float, field(r"UpperLeftPointMtrs\s*=\s*\(([^,]+),([^\)]+)\)"))
    right, bottom = map(float, field(r"LowerRightMtrs\s*=\s*\(([^,]+),([^\)]+)\)"))
    if not left < right or not bottom < top:
        raise ValueError("inverted MOD13Q1 grid metadata")
    return Affine((right - left) / SHAPE[1], 0, left, 0, (bottom - top) / SHAPE[0], top)


def check_hdf(handle, name, expected):
    attrs = handle.attributes()
    identifier = re.search(r'OBJECT\s*=\s*LOCALGRANULEID\b.*?\bVALUE\s*=\s*"([^"]+)"',
                           attrs["CoreMetadata.0"], re.DOTALL)
    if (not identifier or identifier[1] != name + ".hdf"
            or not expected.almost_equals(native_grid(attrs["StructMetadata.0"]), precision=1e-6)):
        raise ValueError("Earthdata HDF identity or native grid differs from the frozen plan")
    facts = {}
    for layer, fill in LAYERS:
        field = handle.select(f"250m 16 days {layer}")
        try:
            _, dimensions, shape, _, _ = field.info()
            meta = field.attributes()
            if dimensions != 2 or tuple(shape) != SHAPE or meta["_FillValue"] != fill:
                raise ValueError(f"unexpected shape or fill for {layer}")
            if layer == "NDVI" and (meta["scale_factor"] not in (10000., .0001) or meta["add_offset"] != 0.):
                raise ValueError("unexpected MOD13Q1 scale or offset")
            facts[layer] = {"fill": fill, "scale_metadata": meta.get("scale_factor")}
        finally:
            field.endaccess()
    return facts


def native_observations(handle, item, county):
    transform = Affine(*item["properties"]["proj:transform"][:6])
    section = geometry_window(SimpleNamespace(transform=transform, height=SHAPE[0], width=SHAPE[1]), [county])
    grid = transform * Affine.translation(section.col_off, section.row_off)
    start = (int(section.row_off), int(section.col_off))
    size = (int(section.height), int(section.width))
    arrays = []
    for layer, _ in LAYERS:
        field = handle.select(f"250m 16 days {layer}")
        try:
            arrays.append(field.get(start=start, count=size))
        finally:
            field.endaccess()
    support = geometry_mask([county], size, grid, invert=True)
    ndvi, quality, day = arrays
    complete = support & np.logical_and.reduce([arr != fill for arr, (_, fill) in zip(arrays, LAYERS)])
    props = item["properties"]
    low, high = [date.fromisoformat(props[k][:10]).timetuple().tm_yday for k in ("start_datetime", "end_datetime")]
    dated = (day >= low) & (day <= high)
    if np.any(complete & ~dated):
        raise ValueError("native joint-valid observation outside the registered interval")
    good = complete & dated & (quality == 0) & (ndvi >= -2000) & (ndvi <= 10000)
    dates = day[good]
    stats = {"joint": int(complete.sum()), "good": int(good.sum()),
             "min_day": int(dates.min()) if dates.size else None,
             "max_day": int(dates.max()) if dates.size else None}
    return support, good, ndvi, stats, grid


def audit():
    assets = earth.inventory()
    if any(not (earth.OUT / f"{name}.receipt.json").exists() for name in assets):
        raise PermissionError("all seven verified Earthdata file receipts are required before pixel QA")
    sys.path.insert(0, str(recovery.OUT / "hdf4-python"))
    from pyhdf.SD import SD, SDC

    _, target = p.register()
    timing_path = p.OUT / "timing.json"
    plan = p.read(timing_path)["plan"]["2025"]
    _, projected = p.inputs.boundaries(target)
    if set(plan) != target:
        raise ValueError("2025 plan changed")
    items, catalogs = {}, []
    for doy in p.META.DOYS:
        start = date(2025, 1, 1) + timedelta(days=doy - 1)
        path = p.OUT / f"catalog-{start}.json"
        catalogs.append(path)
        items.update({v[0]["id"]: v[0] for v in p.META.selected_items(p.read(path), start).values()})
    handles, late_receipts, early_receipts, early_files, facts = {}, {}, {}, set(), {}
    try:
        for name, description in assets.items():
            path = earth.OUT / f"{name}.hdf"
            receipt = earth.OUT / f"{name}.receipt.json"
            if earth.validate(path, name, description) != p.read(receipt):
                raise ValueError("recovered NASA file differs from its ingestion receipt")
            handle = SD(str(path), SDC.READ)
            handles[name] = handle
            facts[name] = check_hdf(handle, name, Affine(*items[name]["properties"]["proj:transform"][:6]))
            late_receipts[name] = receipt

        for row in plan.values():
            for name in row["items"][:len(row["tiles"])]:
                for layer in p.META.LAYERS:
                    href = items[name]["assets"][layer]["href"]
                    path = p.OUT / "headers" / f"{p.sha256(href.encode()).hexdigest()}.json"
                    receipt = p.read(path)
                    if receipt["href"] != href or datetime.fromisoformat(receipt["modified_utc"]) >= recovery.CUTOFF:
                        raise ValueError("early image layer lacks verified forecast-time availability")
                    early_receipts[href] = receipt
                    early_files.add(path)

        early_window = None

        def observation(item, county, crs, proxy, token, receipts):
            nonlocal early_window
            if item["id"] in handles:
                late = native_observations(handles[item["id"]], item, county)
                if (early_window is None or early_window[0] != item["id"].split(".")[2]
                        or early_window[1] is not county
                        or not np.array_equal(early_window[2][0], late[0])
                        or not early_window[2][4].almost_equals(late[4], precision=1e-6)):
                    raise ValueError("native and early archive county windows failed alignment")
                # The verified cell centres can differ in the last decimal
                # place between the STAC affine and the GeoTIFF affine.
                return (*late[:4], early_window[2][4])
            if not item["id"].startswith("MOD13Q1.A2025145."):
                raise ValueError("unverified late COG cannot be used")
            frame = EARLY(item, county, crs, proxy, token, receipts)
            early_window = (item["id"].split(".")[2], county, frame)
            return frame

        files = {Path(__file__), Path(p.pixels.__file__), Path(earth.__file__), timing_path,
                 p.OUT / "registration.json", earth.OUT / "inventory.json",
                 *late_receipts.values(), *early_files, *catalogs}
        p.pixels.observations = observation
        p.pixels.ScanProxy = lambda budget, pin_objects: p.ModisRanges(budget)
        counts = {}
        for code, state in p.TARGET_STATES.items():
            plans = {key: {**row, "status": "timing_ready"} for key, row in plan.items() if key[:2] == code}
            if any(not set(r["items"][len(r["tiles"]):]) <= handles.keys() for r in plans.values()):
                raise ValueError("unverified late granule in frozen plan")
            p.pixels.OUT = OUT / state
            contract = {"files": {str(q.relative_to(p.ROOT)): p.digest(q) for q in files},
                        "county_keys": sorted(plans), "native_layers": facts, "max_range_bytes_per_year": p.CAP}
            freeze(p.pixels.OUT / "registration.json", contract)
            p.pixels.audit_year(2025, contract, projected, {2025: (items, plans)}, early_receipts)
            result = p.load_pixel_year(p.pixels.OUT / "2025.json", set(plans), 2025)
            counts[state] = dict(Counter(r["status"] for r in result.values()))
    finally:
        p.pixels.observations = EARLY
        for handle in handles.values():
            handle.end()
    freeze(OUT / "pixel-summary.json", counts)


def match():
    source, target = p.register()
    summary = OUT / "pixel-summary.json"
    if not summary.is_file():
        raise ValueError("native pixel QA must finish before 2025 matching")
    _, projected = p.inputs.boundaries(target)
    weather_path = p.OUT / "hrrr-weather.json"
    weather = p.read(weather_path)["features"]
    history_paths = p.previous.history_assets()
    levels = p.previous.study.historical_levels(target, history_paths)
    pool, receipts = [], []
    for code, state in p.TARGET_STATES.items():
        path = OUT / state / "2025.json"
        receipts.extend((path, path.with_name("registration.json")))
        keys = {key for key in target if key[:2] == code}
        rows = p.load_pixel_year(path, keys, 2025)
        for key, row in rows.items():
            name = f"2025:{key}"
            if row["status"] == "eligible" and key in levels and name in weather:
                pool.append({"id": name, "state": state, "year": 2025, "history": levels[key],
                             "point": projected[key].representative_point(), "quality": row["support"]["fraction"]})
    donors = p.pair_assignments(pool)
    counts = dict.fromkeys(p.TARGET_STATES.values(), 0)
    for key in donors:
        counts[p.TARGET_STATES[key[5:7]]] += 1
    source_lock = p.OUT / "match-lock.json"
    old = p.read(source_lock)
    source_labels_path = p.previous.study.first.attr.OUT / "outcomes.json"
    labels = p.read(source_labels_path)["outcomes"]
    cutoff = datetime(2024, 7, 25, tzinfo=recovery.CUTOFF.tzinfo)
    source_training = [key for year in p.SRC_YEARS for key in old["donors"][str(year)]
                       if key[5:] in source and labels.get(key, {}).get("status") == "observed"
                       and datetime.fromisoformat(labels[key]["first_release"]) < cutoff]
    source_ready = len(source_training) >= 40 and len({key[5:7] for key in source_training}) >= 4
    gate = source_ready and len(donors) >= 30 and sum(n >= 3 for n in counts.values()) >= 6
    files = (Path(__file__), summary, weather_path, source_lock, source_labels_path, *receipts, *history_paths)
    freeze(OUT / "match-lock.json", {"files": {str(q.relative_to(p.ROOT)): p.digest(q) for q in files},
                                    "source_training": sorted(source_training), "donors": donors,
                                    "matched_by_state": counts, "pre_outcome_support_gate": gate})
    print(f"Matched {len(donors)} target counties. Preregistered pre-outcome support gate: {gate}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    stages = {"audit": audit, "match": match}
    parser.add_argument("stage", choices=stages)
    stages[parser.parse_args().stage]()
