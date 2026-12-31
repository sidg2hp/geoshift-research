"""Audit the fixed earlier Aqua late window on all 18 Ohio 2023 counties."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
import socket
from urllib.parse import urlsplit
from urllib.request import urlopen

from . import modis_earlier_terra as earlier
from . import modis_extended_pixels as primary
from . import modis_panel_preflight as metadata
from . import modis_pixel_panel as pixels
from .imagery import ScanProxy
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-ohio-aqua-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_AQUA_SOURCE_CHECK.md"
LIMIT = 96 * 1024**2
HOST = f"{metadata.ACCOUNT}.blob.core.windows.net"
CUTOFF = "2023-07-25T00:00:00+00:00"


def aqua_products(envelope):
    from affine import Affine
    from rasterio.crs import CRS
    from shapely.ops import unary_union

    start = date(2023, 6, 18)
    shape = unary_union(envelope)
    items = metadata.archive(start, shape.bounds)
    result = {}
    for item in items["features"]:
        if not item["id"].startswith("MYD13Q1.A2023169."):
            continue
        tile = item["id"].split(".")[2]
        prop = item["properties"]
        if (tile in result or item["collection"] != metadata.COLLECTION
                or prop.get("platform") not in (None, "aqua") or ".061." not in item["id"]
                or prop["start_datetime"][:10] != "2023-06-18" or prop["end_datetime"][:10] != "2023-07-03"
                or prop["proj:shape"] != [4800, 4800] or CRS.from_wkt(prop["proj:wkt2"]) != CRS.from_string(metadata.SUN)):
            raise ValueError("ambiguous or inconsistent Aqua window")
        for role in metadata.LAYERS:
            addr = urlsplit(item["assets"][role]["href"])
            if (addr.scheme != "https" or addr.netloc != HOST or addr.query or addr.fragment
                    or not addr.path.startswith(f"/{metadata.CONTAINER}/MYD13Q1/")):
                raise ValueError("unexpected Aqua asset URL")
        result[tile] = item, Affine(*prop["proj:transform"][:6]), None
    return result


def main():
    import rasterio
    from rasterio.crs import CRS
    from rasterio.errors import RasterioIOError

    metadata.STATES.update(primary.ADDED)
    recovery_summary = earlier.OUT / "summary.json"
    before = json.loads(recovery_summary.read_bytes())["2023"]["statuses"]
    if before.get("eligible", 0) >= 5:
        raise ValueError("earlier Terra study did not trigger this separate source check")
    source, projected, plans, pinned = primary.design()
    if source != json.loads((primary.OUT / "registration.json").read_bytes()):
        raise ValueError("primary source registration changed")
    items, mappings = plans[2023]
    keys = sorted(key for key in mappings if key.startswith("39"))
    if len(keys) != 18:
        raise ValueError("unexpected Ohio cohort")
    marker = OUT / "registration.json"
    contract = {"protocol": pixels.digest(PLAN), "source": pixels.digest(Path(__file__)),
                "original": pixels.digest(primary.OUT / "registration.json"),
                "earlier_terra": pixels.digest(recovery_summary), "county_keys": keys, "range_limit": LIMIT}
    if not marker.exists():
        write_private_json(marker, contract)
    if json.loads(marker.read_bytes()) != contract:
        raise ValueError("Aqua source registration changed")
    metadata.OUT = OUT
    (OUT / "headers").mkdir(exist_ok=True)
    geographic, _ = earlier.boundaries(set(keys))
    candidates = aqua_products(list(geographic.values()))
    with urlopen(f"{metadata.API}/api/sas/v1/token/{metadata.ACCOUNT}/{metadata.CONTAINER}", timeout=25) as response:
        token = json.load(response)["token"]
    state = OUT / "2023.json"
    snapshot = json.loads(state.read_bytes()) if state.exists() else {"rows": {}, "reserved_bytes": 0}
    completed = snapshot["rows"]
    if not completed.keys() <= set(keys):
        raise ValueError("Aqua checkpoint contains unregistered cases")
    real_lookup = socket.getaddrinfo

    def dedicated_lookup(host, port, family=0, type=0, proto=0, flags=0):
        return real_lookup(host, port, socket.AF_INET if host == HOST and family == 0 else family, type, proto, flags)

    socket.getaddrinfo = dedicated_lookup
    env = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
           "GDAL_HTTP_TIMEOUT": "38", "GDAL_HTTP_MAX_RETRY": "0", "VSI_CACHE": "FALSE"}
    try:
        with ScanProxy(LIMIT, pin_objects=True) as proxy, rasterio.Env(**env):
            proxy.bytes = snapshot["reserved_bytes"]
            crs = CRS.from_string(metadata.SUN)
            for key in keys:
                if key in completed:
                    continue
                choice = earlier.replacement(mappings[key], items, candidates, 1)
                row = {"status": "alternate_footprint_unresolved"}
                if choice is not None:
                    mapping, source_items = choice
                    urls = [source_items[i]["assets"][role]["href"] for i in mapping["items"] for role in metadata.LAYERS]
                    for href in urls:
                        if href not in pinned:
                            pinned[href] = metadata.timely_headers(href, token)
                    if any(pinned[href] is None for href in urls):
                        row["status"] = "alternate_header_unresolved"
                    elif any(pinned[href]["modified_utc"] >= CUTOFF for href in urls):
                        row["status"] = "late_archive_asset"
                    else:
                        try:
                            row = pixels.metrics(mapping, source_items, projected[key], crs, proxy, token, pinned)
                        except RasterioIOError:
                            row["status"] = "range_budget" if proxy.budget_exhausted else "range_unresolved"
                completed[key] = row
                snapshot["reserved_bytes"] = proxy.bytes
                write_private_json(state, snapshot)
                print(len(completed), row["status"], proxy.bytes, flush=True)
    finally:
        socket.getaddrinfo = real_lookup
    counts = dict(Counter(row["status"] for row in completed.values()))
    result = {"statuses": counts, "gate": counts.get("eligible", 0) >= 12, "reserved_bytes": snapshot["reserved_bytes"]}
    write_private_json(OUT / "summary.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
