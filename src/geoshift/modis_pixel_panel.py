"""Read registered MODIS county windows from the pinned archive versions."""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

from .imagery import ScanProxy
from .modis_panel_preflight import (
    ACCOUNT, API, CONTAINER, DOYS, LAYERS, OUT as PREFLIGHT, STATES, SUN,
    registered_roster, selected_items,
)
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-pixel-panel-v1"
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_PIXEL_PANEL.md"
YEARS = (2022, 2023, 2024)
CAP = 160 * 1024**2
FLOOR = 0.70


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load_design():
    result_path = PREFLIGHT / "results.json"
    preflight = json.loads(result_path.read_text())
    _, projected = registered_roster()
    if (set(projected) != set(preflight["counties"])
            or not any(tuple(study["years"]) == YEARS for study in preflight["qualifying_year_sets"])):
        raise ValueError("three-year panel did not clear the timing gate")
    loaded = {}
    catalogs = {}
    receipts = {}
    for year in YEARS:
        items = {}
        for doy in DOYS:
            start = date(year, 1, 1) + timedelta(days=doy - 1)
            path = PREFLIGHT / f"catalog-{start}.json"
            catalogs[str(start)] = digest(path)
            items.update({v[0]["id"]: v[0] for v in selected_items(json.loads(path.read_text()), start).values()})
        plan = preflight["detail"][str(year)]
        if set(plan) != set(projected):
            raise ValueError("county panel changed")
        for mapping in plan.values():
            if mapping["status"] != "timing_ready":
                continue
            for href in mapping["assets"]:
                path = PREFLIGHT / "headers" / (sha256(href.encode()).hexdigest() + ".json")
                receipt = json.loads(path.read_text())
                limit = datetime(year, 7, 25, tzinfo=timezone.utc).isoformat()
                if receipt["href"] != href or receipt["modified_utc"] >= limit:
                    raise ValueError("pinned archive header is late or inconsistent")
                entry = (digest(path), receipt)
                if receipts.setdefault(href, entry) != entry:
                    raise ValueError("archive header identity changed")
        loaded[year] = (items, plan)
    contract = {"protocol": digest(PROTOCOL), "source": digest(Path(__file__)), "preflight": digest(result_path),
                "catalogs": catalogs, "headers": {href: pair[0] for href, pair in sorted(receipts.items())},
                "years": list(YEARS), "county_keys": sorted(projected), "max_range_bytes_per_year": CAP}
    return contract, projected, loaded, {href: pair[1] for href, pair in receipts.items()}


def observations(item, county, crs, proxy, token, receipts):
    from affine import Affine
    import numpy as np
    import rasterio
    from rasterio.features import geometry_mask, geometry_window

    arrays = []
    props = item["properties"]
    target = Affine(*props["proj:transform"][:6])
    for role in LAYERS:
        href = item["assets"][role]["href"]
        signed = href + "?" + token
        record = receipts[href]
        route = "/" + sha256(href.encode()).hexdigest() + ".tif"
        proxy.assets[route] = signed
        proxy.expected_sizes[signed] = record["bytes"]
        proxy.versions[signed] = record["etag"]
        local = f"http://127.0.0.1:{proxy.server.server_port}{route}"
        with rasterio.open(local) as raster:
            if (raster.crs != crs or tuple(props["proj:shape"]) != raster.shape
                    or not raster.transform.almost_equals(target, precision=1e-6)):
                raise ValueError("COG grid differs from registered native geometry")
            section = geometry_window(raster, [county])
            grid = raster.window_transform(section)
            size = int(section.height), int(section.width)
            arrays.append(raster.read(1, window=section, masked=True))
    support = geometry_mask([county], size, grid, invert=True)
    ndvi, reliability, day = arrays
    complete = support & ~(np.ma.getmaskarray(ndvi) | np.ma.getmaskarray(reliability) | np.ma.getmaskarray(day))
    low, high = [date.fromisoformat(props[k][:10]).timetuple().tm_yday
                 for k in ("start_datetime", "end_datetime")]
    dated = (day.data >= low) & (day.data <= high)
    if np.any(complete & ~dated):
        raise ValueError("joint-valid observation outside nominal interval")
    good = complete & dated & (reliability.data == 0) & (ndvi.data >= -2000) & (ndvi.data <= 10000)
    good_dates = day.data[good]
    stats = {"joint": int(complete.sum()), "good": int(good.sum()),
             "min_day": int(good_dates.min()) if good_dates.size else None,
             "max_day": int(good_dates.max()) if good_dates.size else None}
    return support, good, ndvi.data, stats, grid


def metrics(mapping, items, county, crs, proxy, token, receipts):
    import numpy as np

    results, numbers, block_ids = {}, defaultdict(list), set()
    count = len(mapping["tiles"])
    for index, tile in enumerate(mapping["tiles"]):
        early, late = [observations(items[mapping["items"][i]], county, crs, proxy, token, receipts)
                       for i in (index, index + count)]
        if not np.array_equal(early[0], late[0]) or early[4] != late[4]:
            raise ValueError("county support differed across composites")
        common = early[1] & late[1]
        a, b = [frame[2][common].astype(np.float64) * 0.0001 for frame in (early, late)]
        r, c = np.nonzero(common)
        if r.size:
            grid = early[4]
            gx, gy = grid * (c + 0.5, r + 0.5)
            block_ids.update(zip(np.floor(gx / 10_000).astype(int), np.floor(gy / 10_000).astype(int)))
        for key, value in (("early", a), ("late", b), ("delta", b - a)):
            numbers[key].append(value)
        results[tile] = {"intended": int(early[0].sum()), "common": int(common.sum()),
                         "early": early[3], "late": late[3]}
    intended = sum(x["intended"] for x in results.values())
    common = sum(x["common"] for x in results.values())
    fraction = common / intended if intended else 0.0
    status = "eligible" if fraction >= FLOOR else "below_floor"
    features = {}
    if status == "eligible":
        for key, bounds in numbers.items():
            values = np.concatenate(bounds)
            features[key] = [float(values.mean()), float(values.std()), *map(float, np.quantile(values, [.1, .5, .9]))]
    return {"status": status, "support": {"intended": intended, "common": common, "fraction": fraction,
            "common_10km_blocks": len(block_ids), "tiles": results}, "features": features}


def audit_year(year, contract, projected, by_year, receipts):
    import rasterio
    from rasterio.crs import CRS
    from rasterio.errors import RasterioIOError

    path = OUT / f"{year}.json"
    items, plans = by_year[year]
    initial = {"year": year, "registration": digest(OUT / "registration.json"), "results": {}, "reserved_bytes": 0}
    snapshot = json.loads(path.read_text()) if path.exists() else initial
    if snapshot["registration"] != initial["registration"] or not snapshot["results"].keys() <= plans.keys():
        raise ValueError("pixel checkpoint does not match the frozen year")
    pending = sorted(plans.keys() - snapshot["results"].keys(), key=lambda k: (plans[k]["tiles"], k))
    if not pending:
        return
    environment = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
                   "GDAL_HTTP_TIMEOUT": "38", "GDAL_HTTP_MAX_RETRY": "0", "VSI_CACHE": "FALSE",
                   "CPL_VSIL_CURL_CACHE_SIZE": str(32 * 1024**2)}
    with urlopen(f"{API}/api/sas/v1/token/{ACCOUNT}/{CONTAINER}", timeout=25) as response:
        token = json.load(response)["token"]
    crs = CRS.from_string(SUN)
    with ScanProxy(contract["max_range_bytes_per_year"], pin_objects=True) as proxy, rasterio.Env(**environment):
        proxy.bytes = snapshot["reserved_bytes"]
        for identity in pending:
            plan = plans[identity]
            row = {"status": plan["status"]}
            if plan["status"] == "timing_ready":
                for attempt in range(2):
                    if proxy.budget_exhausted or proxy.fatal_status:
                        row = {"status": "range_budget" if proxy.budget_exhausted else "provider_access"}
                        break
                    try:
                        row = metrics(plan, items, projected[identity], crs, proxy, token, receipts)
                        break
                    except RasterioIOError:
                        row = {"status": "range_budget" if proxy.budget_exhausted else
                               "provider_access" if proxy.fatal_status else "range_unresolved"}
            snapshot["results"][identity] = row
            snapshot["reserved_bytes"] = proxy.bytes
            write_private_json(path, snapshot)
            print(year, len(snapshot["results"]), row["status"], snapshot["reserved_bytes"], flush=True)


def summarize(contract):
    seasons = {}
    for year in YEARS:
        path = OUT / f"{year}.json"
        result = json.loads(path.read_text())
        if (result["registration"] != digest(OUT / "registration.json")
                or set(result["results"]) != set(contract["county_keys"])):
            raise ValueError("full pixel panel is still incomplete")
        counts = defaultdict(Counter)
        for identity, row in result["results"].items():
            counts[STATES[identity[:2]]][row["status"]] += 1
        eligible_tiles = set().union(*(row["support"]["tiles"] for row in result["results"].values()
                                       if row["status"] == "eligible"))
        seasons[year] = {"counts": dict(counts), "eligible_tiles": sorted(eligible_tiles),
                         "reserved_bytes": result["reserved_bytes"]}
    states = sorted(state for state in STATES.values()
                    if all(season["counts"][state]["eligible"] >= 4 for season in seasons.values()))
    tiles = set().union(*(season["eligible_tiles"] for season in seasons.values()))
    result = {"seasons": seasons, "states": states, "tiles": sorted(tiles),
              "gate": len(states) >= 6 and len(tiles) >= 5}
    write_private_json(OUT / "summary.json", result)
    print(json.dumps(result, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("register", "audit", "summarize"))
    parser.add_argument("--year", type=int, choices=YEARS)
    args = parser.parse_args()
    contract, projected, by_year, receipts = load_design()
    path = OUT / "registration.json"
    if args.operation == "register" and not path.exists():
        write_private_json(path, contract)
    if json.loads(path.read_text()) != contract:
        raise ValueError("pixel panel registration has changed")
    if args.operation == "audit":
        if args.year is None:
            parser.error("audit requires --year")
        audit_year(args.year, contract, projected, by_year, receipts)
    if args.operation == "summarize":
        summarize(contract)


if __name__ == "__main__":
    main()
