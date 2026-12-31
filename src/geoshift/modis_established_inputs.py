"""Qualify exact MODIS timing and reuse weather on the fresh development panel."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

from . import modis_panel_preflight as metadata
from .modis_established_roster import OUT as ROSTER, digest
from .modis_weather_anchor import MONTHS, OUT as WEATHER, compute
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-established-inputs-v2"
PREVIOUS = metadata.OUT
YEARS = (2022, 2023, 2024)
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_ESTABLISHED_INPUT_PREFLIGHT.md"


def boundaries(keys):
    import shapefile
    from rasterio.warp import transform
    from shapely.geometry import shape
    from shapely.ops import transform as project

    original, projected = {}, {}
    with ZipFile(metadata.CENSUS) as archive:
        names = {name.rsplit(".", 1)[-1]: name for name in archive.namelist()}
        files = {key: io.BytesIO(archive.read(names[key])) for key in ("shp", "shx", "dbf")}
        with shapefile.Reader(**files, encoding="utf-8") as census:
            for n, record in enumerate(census.iterRecords()):
                key = record["GEOID"]
                if key in keys:
                    if key != record["STATEFP"] + record["COUNTYFP"] or key in original:
                        raise ValueError("invalid fixed Census geometry identity")
                    original[key] = shape(census.shape(n).__geo_interface__)
                    projected[key] = project(lambda x, y: transform("EPSG:4269", metadata.SUN, x, y),
                                             original[key]).buffer(-1000)
    if keys != set(original) or any(geom.is_empty or not geom.is_valid for geom in projected.values()):
        raise ValueError("fresh county boundaries incomplete or invalid")
    return original, projected


def weather(keys):
    paths = {(year, month): WEATHER / f"{year}{month:02d}.parquet" for year in YEARS for month in MONTHS}
    objects = {}
    for path in paths.values():
        receipt = json.loads(path.with_suffix(".json").read_text())
        if path.stat().st_size != receipt["bytes"] or digest(path) != receipt["sha256"]:
            raise ValueError("immutable weather file changed")
        objects[path.name] = receipt["sha256"]
    values, missing = compute(paths, sorted(keys))
    write_private_json(OUT / "weather.json", {"county_years": values, "missing": missing, "objects": objects,
                       "registration": digest(OUT / "registration.json")})
    print(len(values), "complete fresh weather vectors;", len(missing), "missing", flush=True)


def timing(keys):
    older = {value["href"]: (path, value) for path in (PREVIOUS / "headers").glob("*.json")
             for value in [json.loads(path.read_text())]}
    metadata.OUT, metadata.YEARS = OUT, YEARS
    (OUT / "headers").mkdir(exist_ok=True)
    original, projected = boundaries(keys)
    studies, objects = metadata.build_design(original, projected)
    reused = 0
    for href in objects:
        if href in older:
            old_path, receipt = older[href]
            cache = OUT / "headers" / old_path.name
            if cache.exists() and json.loads(cache.read_text()) != receipt:
                raise ValueError("shared object receipt changed")
            if not cache.exists():
                write_private_json(cache, receipt)
            reused += 1
    with urlopen(f"{metadata.API}/api/sas/v1/token/{metadata.ACCOUNT}/{metadata.CONTAINER}", timeout=25) as r:
        token = json.load(r)["token"]
    with ThreadPoolExecutor(max_workers=6) as pool:
        headers = dict(zip(objects, pool.map(lambda href: metadata.timely_headers(href, token), objects)))
    counts, qualified_tiles = {}, set()
    for year, study in studies.items():
        cutoff = datetime(year, 7, 25, tzinfo=timezone.utc).isoformat()
        stats = defaultdict(Counter)
        for key, row in study.items():
            status = row["status"]
            if status == "check_headers":
                receipts = [headers[href] for href in row["assets"]]
                if any(receipt is None for receipt in receipts):
                    status = "unresolved_header"
                elif any(receipt["modified_utc"] >= cutoff for receipt in receipts):
                    status = "late_archive_asset"
                else:
                    status = "timing_ready"
                    qualified_tiles.update(row["tiles"])
            row["status"] = status
            stats[metadata.STATES[key[:2]]][status] += 1
        counts[year] = dict(stats)
    gate = len(qualified_tiles) >= 4 and all(arm["timing_ready"] >= 12 for year in counts.values() for arm in year.values())
    summary = {"by_year_state": counts, "qualified_tiles": sorted(qualified_tiles), "gate": gate,
               "objects": len(objects), "headers_reused": reused, "pinned": sum(r is not None for r in headers.values())}
    write_private_json(OUT / "timing.json", {**summary, "plan": studies,
                       "registration": digest(OUT / "registration.json")})
    print(json.dumps(summary, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("weather", "timing"))
    args = parser.parse_args()
    design = ROSTER / "results.json"
    roster = json.loads(design.read_text())
    keys = {key for arm in roster["by_state"].values() for key in arm["selected"]}
    if roster["status"] != "frozen" or len(keys) != 72:
        raise ValueError("fresh development roster incomplete")
    path = OUT / "registration.json"
    contract = {"roster": digest(design), "protocol": digest(PLAN), "code": digest(Path(__file__)),
                "years": list(YEARS), "keys": sorted(keys)}
    if not path.exists():
        write_private_json(path, contract)
    if json.loads(path.read_text()) != contract:
        raise ValueError("fresh input preflight registration changed")
    if args.kind == "weather":
        weather(keys)
    else:
        timing(keys)


if __name__ == "__main__":
    main()
