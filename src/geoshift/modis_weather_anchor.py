"""Acquire a time-truncated retrospective county weather anchor without outcomes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import Request, urlopen

from .modis_panel_preflight import OUT as PREFLIGHT, STATES
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-weather-anchor-v1"
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_WEATHER_ANCHOR.md"
BASE = "https://noaa-nclimgrid-daily-pds.s3.amazonaws.com/EpiNOAA/v1-0-0/parquet/cty/"
YEARS = (2022, 2023, 2024)
MONTHS = (4, 5, 6, 7)
CAP = 2 * 1024**2


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def acquire(year_month):
    year, month = year_month
    key = f"{year}{month:02d}"
    url = BASE + f"YEAR={year}/STATUS=scaled/{key}.parquet"
    path, receipt = OUT / f"{key}.parquet", OUT / f"{key}.json"
    if receipt.exists():
        record = json.loads(receipt.read_text())
        if record["url"] != url or record["sha256"] != digest(path) or record["bytes"] != path.stat().st_size:
            raise ValueError("weather receipt changed")
        return path
    with urlopen(Request(url, method="HEAD"), timeout=20) as response:
        record = {"url": url, "bytes": int(response.headers["Content-Length"]),
                  "etag": response.headers["ETag"], "modified": response.headers["Last-Modified"]}
        if (response.geturl() != url or response.status != 200 or not 0 < record["bytes"] <= CAP
                or not record["etag"] or record["etag"].startswith("W/")):
            raise ValueError("invalid weather object header")
    with urlopen(Request(url, headers={"If-Match": record["etag"]}), timeout=30) as response:
        if (response.geturl() != url or response.status != 200 or response.headers["ETag"] != record["etag"]
                or int(response.headers["Content-Length"]) != record["bytes"]):
            raise ValueError("weather archive object changed")
        body = response.read(record["bytes"] + 1)
    if len(body) != record["bytes"] or body[:4] != b"PAR1" or body[-4:] != b"PAR1":
        raise ValueError("weather parquet object incomplete")
    path.write_bytes(body)
    write_private_json(receipt, {**record, "sha256": digest(path)})
    return path


def compute(paths, keys):
    import numpy as np
    import pandas as pd
    from fastparquet import ParquetFile

    columns = ["region_type", "fips", "postal_code", "date", "tmax", "tmin", "tavg", "prcp"]
    semantics = ("tmin_mean", "tmax_mean", "tavg_mean", "tmax_max", "prcp_total", "dry_days", "hot_days", "gdd")
    exports = {}
    missing = {}
    for year in YEARS:
        frames = [ParquetFile(paths[year, m]).to_pandas(columns=columns) for m in MONTHS]
        start, stop = date(year, 4, 1), date(year, 7, 24)
        dates = [start + timedelta(days=k) for k in range((stop - start).days + 1)]
        panel = pd.concat(frames, ignore_index=True)
        panel["date"] = pd.to_datetime(panel["date"], errors="raise").dt.date
        panel["fips"] = panel["fips"].astype(str).str.zfill(5)
        panel = panel.loc[panel["fips"].isin(keys) & panel["date"].between(start, stop)]
        for key in keys:
            county = panel.loc[panel["fips"] == key].sort_values("date")
            values = county[["tmin", "tmax", "tavg", "prcp"]].to_numpy(dtype=float)
            name = f"{year}:{key}"
            if (county["date"].tolist() != dates or set(county["region_type"]) != {"cty"}
                    or set(county["postal_code"]) != {STATES[key[:2]]}
                    or not np.isfinite(values).all()):
                missing[name] = "incomplete_or_ambiguous_daily_join"
                continue
            low, high, avg, rain = values.T
            if (np.any(low < -80) or np.any(high > 60) or np.any(low > avg + .03)
                    or np.any(avg > high + .03) or np.any(rain < 0) or np.any(rain > 700)):
                missing[name] = "invalid_weather_units_or_values"
                continue
            daily_month = np.array([d.month for d in dates])
            values = {}
            for month in MONTHS:
                keep = daily_month == month
                lo, hi, aa, rr = low[keep], high[keep], avg[keep], rain[keep]
                gdd = ((np.clip(lo, 10, 30) + np.clip(hi, 10, 30)) / 2 - 10).sum()
                summary = [lo.mean(), hi.mean(), aa.mean(), hi.max(), rr.sum(), (rr < 1).sum(), (hi > 30).sum(), gdd]
                values[str(month)] = {field: float(value) for field, value in zip(semantics, summary)}
            exports[name] = {"days": len(dates), "first": str(start), "last": str(stop), "monthly": values}
    return exports, missing


def main():
    source = PREFLIGHT / "registration.json"
    keys = json.loads(source.read_text())["counties"]
    order = [(year, month) for year in YEARS for month in MONTHS]
    contract = {"preflight": digest(source), "code": digest(Path(__file__)), "protocol": digest(PROTOCOL),
                "county_keys": keys, "objects": [f"{y}{m:02d}" for y, m in order]}
    path = OUT / "registration.json"
    if not path.exists():
        write_private_json(path, contract)
    if json.loads(path.read_text()) != contract:
        raise ValueError("weather registration changed")
    with ThreadPoolExecutor(max_workers=3) as pool:
        paths = dict(zip(order, pool.map(acquire, order)))
    features, missing = compute(paths, keys)
    bytes_read = sum(path.stat().st_size for path in paths.values())
    write_private_json(OUT / "results.json", {"county_years": features, "missing": missing,
                       "bytes": bytes_read, "registration": digest(path)})
    print(len(features), "complete county-years,", len(missing), "missing,", bytes_read, "archive bytes", flush=True)
    if missing:
        raise ValueError("weather panel has unresolved rows")


if __name__ == "__main__":
    main()
