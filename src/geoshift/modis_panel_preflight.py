"""Freeze a broad, outcome-blind crop roster and verify its archive timing."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import io
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

from .modis_county_support import ACCOUNT, API, CENSUS, COLLECTION, CONTAINER, LAYERS, STAC_CAP
from .modis_county_support import OUT as PRIOR
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-panel-preflight-v1"
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_PANEL_PREFLIGHT.md"
STATES = {"18": "IN", "20": "KS", "21": "KY", "26": "MI", "27": "MN", "29": "MO", "46": "SD", "55": "WI"}
YEARS = (2022, 2023, 2024, 2025)
DOYS = (145, 177)
COUNT = 6
MAX_TILES = 12
SUN = "+proj=sinu +lon_0=0 +a=6371007.181 +b=6371007.181 +units=m +no_defs"
MIB = 1024**2


def registered_roster():
    import shapefile
    from rasterio.warp import transform
    from shapely.geometry import shape
    from shapely.ops import transform as project

    exclusion = set(json.loads((PRIOR / "registration.json").read_text())["counties"])
    candidates = defaultdict(list)
    geographic, projected = {}, {}
    with ZipFile(CENSUS) as archive:
        names = {name.rsplit(".", 1)[-1]: name for name in archive.namelist()}
        files = {kind: io.BytesIO(archive.read(names[kind])) for kind in ("shp", "shx", "dbf")}
        with shapefile.Reader(**files, encoding="utf-8") as census:
            for n, record in enumerate(census.iterRecords()):
                state, identity = record["STATEFP"], record["GEOID"]
                if state in STATES and identity not in exclusion:
                    if identity != state + record["COUNTYFP"]:
                        raise ValueError("invalid public county key")
                    candidates[state].append((identity, n))
            for state, counties in sorted(candidates.items()):
                ordered = sorted(counties, key=lambda item: sha256(
                    f"geoshift-modis-panel-preflight-v1:{item[0]}".encode()).hexdigest())
                points = []
                for identity, n in ordered:
                    geom = shape(census.shape(n).__geo_interface__)
                    extent = project(lambda x, y: transform("EPSG:4269", SUN, x, y), geom).buffer(-1000)
                    if not geom.is_valid or not extent.is_valid or extent.is_empty:
                        raise ValueError("invalid county interior")
                    point = extent.representative_point()
                    if any(point.distance(previous) < 55_000 for previous in points):
                        continue
                    if identity in geographic:
                        raise ValueError("duplicate county")
                    points.append(point)
                    geographic[identity] = geom
                    projected[identity] = extent
                    if len(points) == COUNT:
                        break
                if len(points) != COUNT:
                    raise ValueError(f"incomplete county roster in {state}")
    if len(geographic) != COUNT * len(STATES):
        raise ValueError("incomplete planned county roster")
    return geographic, projected


def archive(date_start, bounds):
    archive_path = OUT / f"catalog-{date_start}.json"
    if archive_path.exists():
        payload = archive_path.read_bytes()
    else:
        query = urlencode({"collections": COLLECTION, "bbox": ",".join(map(str, bounds)),
                           "datetime": f"{date_start}T12:00:00Z", "limit": 100})
        url = API + "/api/stac/v1/search?" + query
        with urlopen(url, timeout=30) as response:
            if response.status != 200 or response.geturl() != url:
                raise ValueError("unexpected public catalog origin")
            payload = response.read(STAC_CAP + 1)
    page = json.loads(payload)
    if not 0 < len(payload) <= STAC_CAP or any(link["rel"] == "next" for link in page["links"]):
        raise ValueError("catalog exceeds registered page bound")
    if not archive_path.exists():
        archive_path.write_bytes(payload)
    return page


def selected_items(page, start):
    from affine import Affine
    from rasterio.crs import CRS
    from rasterio.transform import array_bounds
    from shapely.geometry import box

    result = {}
    stop = start + timedelta(days=15)
    product = f"MOD13Q1.A{start.year}{start.timetuple().tm_yday:03d}."
    expected_crs = CRS.from_string(SUN)
    for item in page["features"]:
        properties = item["properties"]
        if not item["id"].startswith(product):
            continue
        tile = item["id"].split(".")[2]
        expected_tile_id = f"51{int(tile[1:3]):03d}{int(tile[4:6]):03d}"
        if (item["collection"] != COLLECTION or properties.get("platform") not in (None, "terra")
                or str(properties["modis:tile-id"]) != expected_tile_id
                or properties["start_datetime"][:10] != str(start)
                or properties["end_datetime"][:10] != str(stop)
                or CRS.from_wkt(properties["proj:wkt2"]) != expected_crs):
            raise ValueError("unexpected Terra geometry identity")
        grid = Affine(*properties["proj:transform"][:6])
        shape = tuple(properties["proj:shape"])
        if (shape != (4800, 4800) or grid.b != 0 or grid.d != 0
                or not 231 < grid.a < 232 or not -232 < grid.e < -231):
            raise ValueError("invalid Terra sinusoidal grid")
        if tile in result:
            raise ValueError("ambiguous Terra item for a registered composite")
        result[tile] = (item, grid, box(*array_bounds(*shape, grid)))
    return result


def asset_url(asset):
    href = asset["href"]
    target = urlsplit(href)
    if (target.scheme != "https" or target.netloc != ACCOUNT + ".blob.core.windows.net"
            or target.query or target.fragment or not target.path.startswith(f"/{CONTAINER}/MOD13Q1/")):
        raise ValueError("unexpected archive asset URL")
    return href


def timely_headers(href, token):
    folder = OUT / "headers"
    key = sha256(href.encode()).hexdigest()
    path = folder / f"{key}.json"
    if path.exists():
        receipt = json.loads(path.read_text())
        if receipt["href"] != href:
            raise ValueError("archive receipt does not match requested object")
        return receipt
    signed = href + "?" + token
    for attempt in range(2):
        try:
            with urlopen(Request(signed, method="HEAD"), timeout=25) as response:
                if response.status != 200 or response.geturl() != signed:
                    raise ValueError("unexpected archive HEAD response")
                etag, size = response.headers["ETag"], int(response.headers["Content-Length"])
                verified_at = parsedate_to_datetime(response.headers["Last-Modified"])
                if not etag or etag.startswith("W/") or size <= 0 or verified_at.tzinfo is None:
                    raise ValueError("incomplete archive object identity")
                record = {"href": href, "etag": etag, "bytes": size,
                          "modified_utc": verified_at.astimezone(timezone.utc).isoformat()}
            write_private_json(path, record)
            return record
        except HTTPError as exc:
            if exc.code < 500 or attempt:
                return None
        except (URLError, TimeoutError):
            if attempt:
                return None


def build_design(geographic, projected):
    from shapely.ops import unary_union

    bounds = unary_union(list(geographic.values())).bounds
    years, objects, all_tiles = {}, set(), set()
    for year in YEARS:
        days = [date(year, 1, 1) + timedelta(days=doy - 1) for doy in DOYS]
        early, late = [selected_items(archive(day, bounds), day) for day in days]
        present = {tile: early.get(tile, late.get(tile))[2] for tile in early.keys() | late.keys()}
        for first, a in present.items():
            for second, b in present.items():
                if first < second and a.intersection(b).area > 1:
                    raise ValueError("overlapping nominal MODIS tile footprints")
        plans = {}
        for identity, county in projected.items():
            tiles = sorted(tile for tile in present if county.intersection(present[tile]).area > 0)
            all_tiles.update(tiles)
            area = unary_union([present[tile].buffer(0.001) for tile in tiles])
            if not area.covers(county) or not all(tile in early and tile in late for tile in tiles):
                plans[identity] = {"status": "missing_footprint", "tiles": tiles}
                continue
            if not all(early[tile][1].almost_equals(late[tile][1], precision=1e-6) for tile in tiles):
                plans[identity] = {"status": "grid_mismatch", "tiles": tiles}
                continue
            frames = [group[tile][0] for group in (early, late) for tile in tiles]
            links = [asset_url(frame["assets"][role]) for frame in frames for role in LAYERS]
            plans[identity] = {"status": "check_headers", "tiles": tiles,
                               "items": [frame["id"] for frame in frames], "assets": links}
            objects.update(links)
        years[year] = plans
    if len(all_tiles) > MAX_TILES or len(objects) > len(YEARS) * MAX_TILES * len(DOYS) * len(LAYERS):
        raise ValueError("preflight request roster exceeded registered cap")
    return years, sorted(objects)


def summarize(years, headers, projected):
    detail = {}
    counts = {}
    for year, plan in sorted(years.items()):
        timing_cut = datetime(year, 7, 25, tzinfo=timezone.utc).isoformat()
        detail[year] = {}
        by_state = defaultdict(Counter)
        for identity, mapping in plan.items():
            status = mapping["status"]
            if status == "check_headers":
                assets = [headers.get(url) for url in mapping["assets"]]
                if any(value is None for value in assets):
                    status = "unresolved_header"
                elif any(value["modified_utc"] >= timing_cut for value in assets):
                    status = "late_archive_asset"
                else:
                    status = "timing_ready"
            point = projected[identity].representative_point()
            block = [int(point.x // 100_000), int(point.y // 100_000)]
            detail[year][identity] = {**mapping, "status": status, "block_100km": block}
            by_state[STATES[identity[:2]]][status] += 1
        counts[year] = dict(by_state)

    from itertools import combinations

    qualifying = []
    for selection in combinations(YEARS, 3):
        retained = sorted(state for state in STATES.values()
                          if all(counts[year][state]["timing_ready"] >= 4 for year in selection))
        tiles = set().union(*(entry["tiles"] for year in selection for identity, entry in detail[year].items()
                            if STATES[identity[:2]] in retained and entry["status"] == "timing_ready"))
        if len(retained) >= 6 and len(tiles) >= 5:
            qualifying.append({"years": selection, "states": retained, "tiles": sorted(tiles)})
    return {"by_year_state": counts, "qualifying_year_sets": qualifying, "detail": detail}


def main():
    geographic, projected = registered_roster()
    contract = {"protocol": sha256(PROTOCOL.read_bytes()).hexdigest(), "code": sha256(Path(__file__).read_bytes()).hexdigest(),
                "census": sha256(CENSUS.read_bytes()).hexdigest(), "counties": sorted(geographic),
                "previous_roster": sha256((PRIOR / "registration.json").read_bytes()).hexdigest(),
                "decision": "July 25 00:00 UTC", "years": list(YEARS)}
    registration = OUT / "registration.json"
    if registration.exists():
        if json.loads(registration.read_bytes()) != contract:
            raise ValueError("preflight registration changed")
    else:
        write_private_json(registration, contract)
    (OUT / "headers").mkdir(exist_ok=True)
    years, objects = build_design(geographic, projected)
    write_private_json(OUT / "request-design.json", years)
    print(f"Registered {len(geographic)} counties and {len(objects)} COG object headers", flush=True)
    with urlopen(f"{API}/api/sas/v1/token/{ACCOUNT}/{CONTAINER}", timeout=25) as response:
        token = json.load(response)["token"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        headers = dict(zip(objects, pool.map(lambda href: timely_headers(href, token), objects)))
    result = summarize(years, headers, projected)
    write_private_json(OUT / "results.json", {**contract, **result, "requested_objects": len(objects),
                      "pinned_objects": sum(value is not None for value in headers.values())})
    print(json.dumps({k: v for k, v in result.items() if k != "detail"}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
