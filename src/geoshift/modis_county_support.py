"""Outcome-blind MODIS support audit in buffered Census county interiors."""
from collections import defaultdict
from datetime import date
from hashlib import sha256
import io
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

from .imagery import ScanProxy
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-county-support-v1"
CENSUS = PRIVATE.parent / "modis-source-audit" / "cb_2022_us_county_500k.zip"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_COUNTY_SUPPORT.md"
API = "https://planetarycomputer.microsoft.com"
COLLECTION = "modis-13Q1-061"
ACCOUNT = "modiseuwest"
CONTAINER = "modis-061-cogs"
STATES = {"27": "MN", "29": "MO", "46": "SD", "55": "WI"}
WINDOWS = (("2022-05-25", "2022-06-09"), ("2022-06-26", "2022-07-11"))
LAYERS = tuple("250m_16_days_" + suffix for suffix in
               ("NDVI", "pixel_reliability", "composite_day_of_the_year"))
CUTOFF = date(2022, 7, 15)
STAC_CAP = 2 * 1024**2
RANGE_CAP = 64 * 1024**2


def census_roster():
    import shapefile
    from shapely.geometry import shape

    counties = defaultdict(list)
    with ZipFile(CENSUS) as archive:
        paths = {member.rsplit(".", 1)[-1]: member for member in archive.namelist()}
        components = {ext: io.BytesIO(archive.read(paths[ext])) for ext in ("shp", "shx", "dbf")}
        with shapefile.Reader(**components, encoding="utf-8") as reader:
            for number, record in enumerate(reader.iterRecords()):
                state = record["STATEFP"]
                if state in STATES:
                    geoid = record["GEOID"]
                    if geoid != state + record["COUNTYFP"]:
                        raise ValueError("county GEOID disagrees with Census keys")
                    counties[state].append((geoid, number))
            roster = {}
            for state, entries in sorted(counties.items()):
                if len({key for key, _ in entries}) != len(entries):
                    raise ValueError("duplicate county code")
                presorted = sorted(entries, key=lambda entry: sha256(
                    f"geoshift-modis-county-support-v1:{entry[0]}".encode()).hexdigest())
                for geoid, number in presorted[:4]:
                    polygon = shape(reader.shape(number).__geo_interface__)
                    if not polygon.is_valid:
                        raise ValueError("invalid Census county polygon")
                    roster[geoid] = polygon
    if len(roster) != 16:
        raise ValueError("incomplete Census roster")
    return roster


def catalog(roster):
    from shapely.ops import unary_union

    bounds = unary_union(list(roster.values())).bounds
    params = urlencode({"collections": COLLECTION, "bbox": ",".join(map(str, bounds)),
                        "datetime": WINDOWS[0][0] + "T00:00:00Z/" + WINDOWS[-1][1] + "T23:59:59Z",
                        "limit": 100})
    url = API + "/api/stac/v1/search?" + params
    with urlopen(url, timeout=30) as response:
        if response.geturl() != url:
            raise ValueError("unexpected MODIS catalog redirect")
        payload = response.read(STAC_CAP)
    if not 0 < len(payload) < STAC_CAP:
        raise ValueError("MODIS catalog exceeded cap")
    page = json.loads(payload)
    if any(link["rel"] == "next" for link in page["links"]):
        raise ValueError("incomplete MODIS catalog")
    (OUT / "catalog.json").write_bytes(payload)
    items = defaultdict(dict)
    for item in page["features"]:
        props = item["properties"]
        start = props["start_datetime"][:10]
        end = props["end_datetime"][:10]
        window = (start, end)
        if props["platform"] != "terra" or not item["id"].startswith("MOD13Q1.") or window not in WINDOWS:
            continue
        if not date.fromisoformat(start) < date.fromisoformat(end) < CUTOFF:
            raise ValueError("unexpected MODIS nominal interval")
        tile = props["modis:tile-id"]
        if window in items[tile]:
            raise ValueError("ambiguous MODIS tile vintage")
        items[tile][window] = item
    if not items:
        raise ValueError("MODIS catalog has no registered Terra windows")
    return items


def projected_roster(roster, items):
    from affine import Affine
    from rasterio.crs import CRS
    from rasterio.transform import array_bounds
    from rasterio.warp import transform
    from shapely.geometry import box
    from shapely.ops import transform as transform_shape, unary_union

    reference = next(item for by_window in items.values() for item in by_window.values())
    crs = CRS.from_wkt(reference["properties"]["proj:wkt2"])
    shapes = {}
    for geoid, bounds in roster.items():
        geometry = transform_shape(lambda x, y: transform("EPSG:4269", crs, x, y), bounds).buffer(-1000)
        if geometry.is_empty or not geometry.is_valid:
            raise ValueError("county interior buffer is empty or invalid")
        shapes[geoid] = geometry
    grids = {}
    for tile, by_window in items.items():
        if set(by_window) != set(WINDOWS):
            continue
        a, b = [by_window[w]["properties"] for w in WINDOWS]
        fields = ("proj:wkt2", "proj:shape", "proj:transform")
        if any(a[k] != b[k] for k in fields) or CRS.from_wkt(a["proj:wkt2"]) != crs:
            raise ValueError("county-audit MODIS grids differ")
        grid = Affine(*a["proj:transform"])
        if a["proj:shape"] != [4800, 4800] or not 231 < grid.a < 232 or not -232 < grid.e < -231:
            raise ValueError("unexpected MODIS affine or shape")
        grids[tile] = box(*array_bounds(*a["proj:shape"], grid))
    for left, a in grids.items():
        for right, b in grids.items():
            if left < right and a.intersection(b).area > 1:
                raise ValueError("overlapping native MODIS tile interiors")
    planned = {}
    for geoid, county in shapes.items():
        selected = [tile for tile, extent in sorted(grids.items())
                    if extent.intersection(county).area > 0]
        extent = unary_union([grids[tile].buffer(0.001) for tile in selected])
        planned[geoid] = (county, selected if extent.covers(county) else [])
    return crs, planned


def asset_route(asset, proxy, token, receipts):
    href = asset["href"]
    target = urlsplit(href)
    if (target.scheme != "https" or target.netloc != ACCOUNT + ".blob.core.windows.net"
            or target.query or target.fragment or not target.path.startswith("/" + CONTAINER + "/MOD13Q1/")):
        raise ValueError("unexpected MODIS COG origin")
    signed = href + "?" + token
    if href not in receipts:
        with urlopen(Request(signed, method="HEAD"), timeout=25) as response:
            if response.geturl() != signed or response.status != 200:
                raise ValueError("unexpected MODIS COG HEAD response")
            receipts[href] = {"etag": response.headers["ETag"], "bytes": int(response.headers["Content-Length"])}
    route = "/" + sha256(href.encode()).hexdigest() + ".tif"
    proxy.assets[route] = signed
    proxy.expected_sizes[signed] = receipts[href]["bytes"]
    return f"http://127.0.0.1:{proxy.server.server_port}{route}", signed, receipts[href]["etag"]


def window_data(item, geography, crs, proxy, token, receipts):
    from affine import Affine
    import numpy as np
    import rasterio
    from rasterio.features import geometry_mask, geometry_window

    assets = []
    properties = item["properties"]
    for layer in LAYERS:
        route, signed, etag = asset_route(item["assets"][layer], proxy, token, receipts)
        with rasterio.open(route) as source:
            if (source.crs != crs or source.shape != tuple(properties["proj:shape"])
                    or not source.transform.almost_equals(Affine(*properties["proj:transform"]), precision=1e-6)):
                raise ValueError("MODIS COG differs from the catalog grid")
            window = geometry_window(source, [geography])
            support = geometry_mask([geography], (int(window.height), int(window.width)),
                                    source.window_transform(window), invert=True)
            assets.append(source.read(1, window=window, masked=True))
        if proxy.versions.get(signed) != etag:
            raise ValueError("MODIS COG range ETag changed")
    ndvi, reliability, days = assets
    complete = support & ~(np.ma.getmaskarray(ndvi) | np.ma.getmaskarray(reliability) | np.ma.getmaskarray(days))
    good_range = np.isfinite(ndvi.data) & (ndvi.data >= -2000) & (ndvi.data <= 10000)
    first = date.fromisoformat(properties["start_datetime"][:10]).timetuple().tm_yday
    last = date.fromisoformat(properties["end_datetime"][:10]).timetuple().tm_yday
    in_window = (days.data >= first) & (days.data <= last)
    if (complete & ~in_window).any():
        raise ValueError("complete MODIS pixel has an out-of-window observation")
    good = complete & good_range & in_window & (reliability.data == 0)
    return support, complete, good, days.data[good]


def counts(geography, tiles, items, crs, proxy, token, receipts):
    import numpy as np

    per_window = [{"joint": 0, "good": 0, "first_day": None, "last_day": None} for _ in WINDOWS]
    tested, common = 0, 0
    for tile in tiles:
        by_window = items[tile]
        checks = [window_data(by_window[w], geography, crs, proxy, token, receipts) for w in WINDOWS]
        if not np.array_equal(checks[0][0], checks[1][0]):
            raise ValueError("MODIS county coverage moved between windows")
        tested += int(checks[0][0].sum())
        common += int(np.count_nonzero(checks[0][2] & checks[1][2]))
        for stats, (_, joint, good, days) in zip(per_window, checks):
            stats["joint"] += int(joint.sum())
            stats["good"] += int(good.sum())
            if days.size:
                low, high = int(days.min()), int(days.max())
                stats["first_day"] = min(stats["first_day"], low) if stats["first_day"] is not None else low
                stats["last_day"] = max(stats["last_day"], high) if stats["last_day"] is not None else high
    status = "passes" if tested and common / tested >= 0.70 else "below_floor" if tested else "no_grid_support"
    return {"status": status, "intended": tested, "common_good": common, "windows": per_window, "tiles": tiles}


def main():
    import rasterio

    roster = census_roster()
    OUT.mkdir(exist_ok=True)
    contract = {"counties": sorted(roster), "protocol": sha256(PLAN.read_bytes()).hexdigest(),
                "source": sha256(Path(__file__).read_bytes()).hexdigest(),
                "census": sha256(CENSUS.read_bytes()).hexdigest(), "cutoff": CUTOFF.isoformat()}
    with (OUT / "registration.json").open("x") as file:
        json.dump(contract, file, sort_keys=True)
    items = catalog(roster)
    crs, plan = projected_roster(roster, items)
    with urlopen(f"{API}/api/sas/v1/token/{ACCOUNT}/{CONTAINER}", timeout=25) as response:
        token = json.load(response)["token"]
    receipts, results = {}, {}
    env = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
           "GDAL_HTTP_TIMEOUT": "40", "GDAL_HTTP_MAX_RETRY": "0", "VSI_CACHE": "FALSE"}
    with ScanProxy(RANGE_CAP, pin_objects=True) as proxy, rasterio.Env(**env):
        for geoid, (county, tiles) in plan.items():
            results[geoid] = counts(county, tiles, items, crs, proxy, token, receipts)
            snapshot = {**contract, "results": results, "assets": receipts, "reserved_bytes": proxy.bytes}
            write_private_json(OUT / "checkpoint.json", snapshot)
            print(STATES[geoid[:2]], results[geoid]["status"], results[geoid]["intended"],
                  results[geoid]["common_good"], flush=True)
    write_private_json(OUT / "results.json", snapshot)


if __name__ == "__main__":
    main()
