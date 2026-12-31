"""Verify NOAA operational HRRR cycles and extract the registered weather features."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from itertools import product
from statistics import mean
from urllib.request import Request, urlopen

from .modis_fresh_sources import freeze

BASE = "https://noaa-hrrr-bdp-pds.s3.amazonaws.com"
MONTHS = (4, 5, 6, 7)
DAYS = (1, 8, 15, 22)
FIELDS = ("TMP", "DPT")
BUDGET = 320 * 1024**2


def pin(url, run):
    with urlopen(Request(url, method="HEAD"), timeout=22) as response:
        etag = response.headers["ETag"]
        updated = parsedate_to_datetime(response.headers["Last-Modified"])
        size = int(response.headers["Content-Length"])
        if (response.geturl() != url or response.status != 200 or not etag or etag.startswith("W/")
                or not 0 < size < 300 * 1024**2 or not run <= updated < run + timedelta(hours=12)
                or updated >= datetime(run.year, 7, 25, tzinfo=timezone.utc)):
            raise ValueError("HRRR archive object lacks a contemporaneous immutable receipt")
    return {"url": url, "etag": etag, "modified_utc": updated.isoformat(), "bytes": size}


def fetch(asset, window=None):
    headers = {"If-Match": asset["etag"]}
    size = asset["bytes"]
    if window is not None:
        first, last = window
        size = last - first + 1
        headers["Range"] = f"bytes={first}-{last}"
    with urlopen(Request(asset["url"], headers=headers), timeout=30) as response:
        if (response.geturl() != asset["url"] or response.headers["ETag"] != asset["etag"]
                or int(response.headers["Content-Length"]) != size):
            raise ValueError("HRRR object or byte count changed")
        if window is None:
            if response.status != 200:
                raise ValueError("unexpected HRRR index status")
        elif (response.status != 206
              or response.headers["Content-Range"] != f"bytes {first}-{last}/{asset['bytes']}"):
            raise ValueError("unexpected HRRR byte range")
        data = response.read(size + 1)
    if len(data) != size:
        raise ValueError("incomplete HRRR payload")
    return data


def inventory(run):
    url = f"{BASE}/hrrr.{run:%Y%m%d}/conus/hrrr.t00z.wrfsfcf00.grib2"
    grib, idx = pin(url, run), pin(url + ".idx", run)
    if idx["bytes"] > 65536:
        raise ValueError("HRRR index exceeds its byte cap")
    raw = fetch(idx)
    lines = [line.split(":") for line in raw.decode("ascii").splitlines()]
    starts = [int(line[1]) for line in lines]
    if starts != sorted(set(starts)) or starts[0] != 0 or starts[-1] >= grib["bytes"]:
        raise ValueError("invalid HRRR index offsets")
    windows = {}
    for field in FIELDS:
        found = [i for i, line in enumerate(lines)
                 if line[2:6] == [f"d={run:%Y%m%d%H}", field, "2 m above ground", "anl"]]
        if len(found) != 1:
            raise ValueError("missing or ambiguous registered HRRR field")
        i = found[0]
        stop = starts[i + 1] if i + 1 < len(starts) else grib["bytes"]
        windows[field] = [starts[i], stop - 1]
    return {"grib": grib, "index": {**idx, "sha256": sha256(raw).hexdigest()}, "windows": windows}


def samples(data, field, run, points, sinusoidal):
    import numpy as np
    from rasterio.io import MemoryFile
    from rasterio.warp import transform

    if not data.startswith(b"GRIB") or not data.endswith(b"7777"):
        raise ValueError("incomplete GRIB message")
    stamp = str(int(run.timestamp()))
    with MemoryFile(data) as memory, memory.open() as raster:
        tags = raster.tags(1)
        if (raster.count != 1 or raster.shape != (1059, 1799) or raster.crs is None
                or raster.transform.b != 0 or raster.transform.d != 0
                or not 2999 < raster.transform.a < 3001 or not -3001 < raster.transform.e < -2999
                or tags["GRIB_ELEMENT"] != field or tags["GRIB_UNIT"] != "[C]"
                or tags["GRIB_REF_TIME"] != stamp or tags["GRIB_VALID_TIME"] != stamp
                or tags["GRIB_FORECAST_SECONDS"] != "0"):
            raise ValueError("unexpected HRRR grid, field, units or analysis time")
        xs, ys = transform(sinusoidal, raster.crs, [p.x for p in points], [p.y for p in points])
        grid = {"crs": raster.crs.to_wkt(), "transform": list(raster.transform)[:6],
                "shape": list(raster.shape), "units": tags["GRIB_UNIT"]}
        values = [float(x[0]) if not np.ma.getmaskarray(x)[0] and -85 < x[0] < 65 else None
                  for x in raster.sample(zip(xs, ys), masked=True)]
    return values, grid


def run_weather(out, years_to_counties, geometry, sinusoidal):
    runs = [datetime(y, m, d, tzinfo=timezone.utc) for y, m, d in
            product(sorted(years_to_counties), MONTHS, DAYS)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        catalog = dict(zip((t.isoformat() for t in runs), pool.map(inventory, runs)))
    size = sum(hi - lo + 1 for entry in catalog.values() for lo, hi in entry["windows"].values())
    if size > BUDGET:
        raise ValueError("bounded weather transfer exceeds its registered cap")
    freeze(out / "hrrr-inventory.json", {"cycles": catalog, "bytes_planned": size})

    def extract(run):
        keys = sorted(years_to_counties[run.year])
        entry = catalog[run.isoformat()]
        points = [geometry[key].representative_point() for key in keys]
        values, grids, hashes = {}, {}, {}
        for field, window in entry["windows"].items():
            data = fetch(entry["grib"], window)
            values[field], grids[field] = samples(data, field, run, points, sinusoidal)
            hashes[field] = sha256(data).hexdigest()
        if grids["TMP"] != grids["DPT"]:
            raise ValueError("HRRR field grids disagree within a cycle")
        series = {}
        for key, temp, dew in zip(keys, values["TMP"], values["DPT"]):
            series[key] = [temp, dew] if temp is not None and dew is not None and dew <= temp + .5 else None
        path = out / "hrrr-cycles" / f"{run:%Y%m%d}.json"
        freeze(path, {"cycle": run.isoformat(), "source": entry, "grib_sha256": hashes,
                      "grid": grids["TMP"], "county_samples": series})
        return series

    with ThreadPoolExecutor(max_workers=6) as pool:
        by_cycle = dict(zip(runs, pool.map(extract, runs)))
    complete, missing = {}, {}
    for year, keys in sorted(years_to_counties.items()):
        for key in sorted(keys):
            values = [[by_cycle[datetime(year, m, day, tzinfo=timezone.utc)][key] for day in DAYS]
                      for m in MONTHS]
            name = f"{year}:{key}"
            if any(pair is None for month in values for pair in month):
                missing[name] = "missing_or_invalid_cycle_sample"
                continue
            complete[name] = [mean(row[i] for row in month) for month in values for i in range(len(FIELDS))]
    freeze(out / "hrrr-weather.json", {"cycles": len(runs), "bytes_planned": size,
                                      "features": complete, "missing": missing})
    print(f"Operational weather decoded for {len(complete)} county-years across {len(runs)} cycles", flush=True)
