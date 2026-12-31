"""Audit timely original granules and recover an operational HRRR index."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import modis_pivot_replication as pivot
from .modis_fresh_sources import freeze
from .pilot import PRIVATE

OUT = PRIVATE / "modis-pivot-source-recovery-v1"
PLAN = pivot.ROOT / "docs/PIVOT_SOURCE_RECOVERY_ADDENDUM.md"
CUTOFF = datetime(2025, 7, 25, tzinfo=timezone.utc)


def register():
    source, target = pivot.register()
    paths = [PLAN, Path(__file__), pivot.OUT / "registration.json", pivot.OUT / "timing.json"]
    freeze(OUT / "registration.json", {"files": {str(p.relative_to(pivot.ROOT)): pivot.digest(p) for p in paths}})
    return source, target


def operational_weather(source, target):
    strict_pin = pivot.weather.pin

    def pin(url, run):
        if not url.endswith(".idx"):
            return strict_pin(url, run)
        with urlopen(Request(url, method="HEAD"), timeout=22) as response:
            etag = response.headers["ETag"]
            updated = parsedate_to_datetime(response.headers["Last-Modified"])
            size = int(response.headers["Content-Length"])
            if (response.geturl() != url or response.status != 200 or not etag or etag.startswith("W/")
                    or not 0 < size <= 65536
                    or not run <= updated < datetime(run.year, 7, 25, tzinfo=timezone.utc)):
                raise ValueError("HRRR range index does not meet the forecast cutoff")
        return {"url": url, "etag": etag, "modified_utc": updated.isoformat(), "bytes": size}

    pivot.weather.pin = pin
    _, geo = pivot.inputs.boundaries(source | target)
    year_keys = {**dict.fromkeys(pivot.SRC_YEARS, source), **dict.fromkeys(pivot.TEST_YEARS, target)}
    pivot.weather.run_weather(OUT, year_keys, geo, pivot.META.SUN)
    freeze(pivot.OUT / "hrrr-weather.json", {**pivot.read(OUT / "hrrr-weather.json"),
                                             "recovery_registration": pivot.digest(OUT / "registration.json"),
                                             "catalog": pivot.digest(OUT / "hrrr-inventory.json")})


def granule(name):
    query = urlencode({"short_name": "MOD13Q1", "version": "061", "provider": "LPCLOUD",
                       "producer_granule_id": name, "page_size": 2})
    url = "https://cmr.earthdata.nasa.gov/search/granules.umm_json?" + query
    with urlopen(url, timeout=22) as response:
        body = response.read(512 * 1024 + 1)
    if len(body) > 512 * 1024:
        raise ValueError("NASA granule response exceeds metadata cap")
    response = json.loads(body)
    if response["hits"] != 1 or len(response["items"]) != 1:
        return {"status": "not_unique", "hits": response["hits"]}
    record = response["items"][0]
    umm = record["umm"]
    if umm["GranuleUR"] != name or record["meta"]["provider-id"] != "LPCLOUD":
        raise ValueError("source granule identity mismatch")
    inserts = [datetime.fromisoformat(d["Date"]) for d in umm.get("ProviderDates", []) if d["Type"] == "Insert"]
    urls = [r["URL"] for r in umm.get("RelatedUrls", []) if r["Type"] == "GET DATA" and r["URL"].endswith(name + ".hdf")]
    status = "timely_insert" if len(inserts) == 1 and inserts[0] < CUTOFF else "unverified_timely_insert"
    return {"status": status, "meta": record["meta"], "provider_dates": umm.get("ProviderDates"),
            "data_granule": umm.get("DataGranule"), "download_urls": urls,
            "response_sha256": pivot.sha256(body).hexdigest()}


def original_granules(_source, target):
    plan = pivot.read(pivot.OUT / "timing.json")["plan"]["2025"]
    if set(plan) != target:
        raise ValueError("source recovery would extend the frozen roster")
    names = sorted({item for row in plan.values() for item in row.get("items", [])})
    with ThreadPoolExecutor(max_workers=5) as pool:
        catalog = dict(zip(names, pool.map(granule, names)))
    ready = sum(bool(row.get("items")) and all(catalog[n]["status"] == "timely_insert" for n in row["items"])
                for row in plan.values())
    result = {"granules": catalog, "timely_metadata_counties": ready, "planned_counties": len(plan),
              "status": "metadata_only_no_pixel_qualification"}
    freeze(OUT / "original-terra-cmr.json", result)
    print(f"Original Terra metadata shows timely publication for {ready}/{len(plan)} counties", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    stages = {"weather": operational_weather, "cmr": original_granules}
    parser.add_argument("stage", choices=stages)
    args = parser.parse_args()
    stages[args.stage](*register())
