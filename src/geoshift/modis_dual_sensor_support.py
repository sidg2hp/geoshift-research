"""Measure fully dated Terra-first pixel fallback on the frozen Ohio rows."""
from collections import Counter
import json
from pathlib import Path
import socket
from urllib.request import urlopen

from . import modis_aqua_source as aqua
from . import modis_earlier_terra as earlier
from . import modis_extended_pixels as primary
from . import modis_panel_preflight as metadata
from . import modis_pixel_panel as pixels
from .imagery import ScanProxy
from .modis_cog_transport import ModisRanges
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-ohio-dual-sensor-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_DUAL_SENSOR_COVERAGE.md"
CAP = 48 * 1024**2


def count_coverage(early, terra, aqua_window):
    import numpy as np

    if (not np.array_equal(early[0], terra[0]) or not np.array_equal(early[0], aqua_window[0])
            or not (early[4] == terra[4] == aqua_window[4])):
        raise ValueError("sensor footprints disagree at the grid-cell level")
    fallback = ~terra[1] & aqua_window[1] & early[1]
    return {"intended": int(early[0].sum()), "terra": int((early[1] & terra[1]).sum()),
            "aqua": int((early[1] & aqua_window[1]).sum()), "fallback": int(fallback.sum())}


def scan():
    import rasterio
    from rasterio.crs import CRS
    from rasterio.errors import RasterioIOError

    metadata.STATES.update(primary.ADDED)
    fixed = aqua.OUT / "summary.json"
    if json.loads(fixed.read_bytes())["gate"]:
        raise ValueError("fixed Aqua passed and did not trigger the dual-sensor check")
    source, projected, by_year, pinned = primary.design()
    registration = primary.OUT / "registration.json"
    if source != json.loads(registration.read_bytes()):
        raise ValueError("original panel registration changed")
    items, mappings = by_year[2023]
    keys = sorted(key for key in mappings if key[:2] == "39")
    original_results = json.loads((primary.OUT / "2023.json").read_bytes())["results"]
    independent = json.loads((aqua.OUT / "2023.json").read_bytes())["rows"]
    headers = sorted((aqua.OUT / "headers").glob("*.json"))
    if len(keys) != 18 or not headers:
        raise ValueError("incomplete dual-sensor source roster")
    for path in headers:
        value = json.loads(path.read_bytes())
        pinned[value["href"]] = value
    catalog = aqua.OUT / "catalog-2023-06-18.json"
    marker = OUT / "registration.json"
    contract = {"algorithm": pixels.digest(Path(__file__)), "protocol": pixels.digest(PLAN),
                "terra": pixels.digest(registration), "aqua": pixels.digest(fixed),
                "catalog": pixels.digest(catalog), "headers": {p.name: pixels.digest(p) for p in headers},
                "keys": keys, "budget_per_route": CAP}
    if not marker.exists():
        write_private_json(marker, contract)
    if json.loads(marker.read_bytes()) != contract:
        raise ValueError("dual-sensor registration changed")
    metadata.OUT = aqua.OUT
    original, _ = earlier.boundaries(set(keys))
    candidates = aqua.aqua_products(list(original.values()))
    with urlopen(f"{metadata.API}/api/sas/v1/token/{metadata.ACCOUNT}/{metadata.CONTAINER}", timeout=25) as r:
        token = json.load(r)["token"]
    checkpoint = OUT / "2023.json"
    saved = (json.loads(checkpoint.read_bytes()) if checkpoint.exists() else
             {"rows": {}, "bytes": {"terra": 0, "aqua": 0}})
    env = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
           "GDAL_HTTP_TIMEOUT": "42", "GDAL_HTTP_MAX_RETRY": "0", "VSI_CACHE": "FALSE"}
    crs = CRS.from_string(metadata.SUN)
    real_dns = socket.getaddrinfo

    def ipv4(host, port, family=0, type=0, proto=0, flags=0):
        return real_dns(host, port, socket.AF_INET if host == aqua.HOST and family == 0 else family, type, proto, flags)

    socket.getaddrinfo = ipv4
    try:
        with ModisRanges(CAP) as terra_route, ScanProxy(CAP, pin_objects=True) as aqua_route, rasterio.Env(**env):
            terra_route.bytes = saved["bytes"]["terra"]
            aqua_route.bytes = saved["bytes"]["aqua"]
            for key in keys:
                if key in saved["rows"]:
                    continue
                mapping = mappings[key]
                changed = earlier.replacement(mapping, items, candidates, 1)
                row = {"status": "unresolved"}
                if changed is not None:
                    altered, products = changed
                    n = len(mapping["tiles"])
                    urls = [products[i]["assets"][role]["href"] for i in altered["items"] for role in metadata.LAYERS]
                    if all(href in pinned and pinned[href]["modified_utc"] < aqua.CUTOFF for href in urls):
                        try:
                            counts = Counter()
                            for early_id, terra_id, aqua_id in zip(mapping["items"][:n], mapping["items"][n:], altered["items"][n:]):
                                args = projected[key], crs
                                frames = (pixels.observations(products[i], *args, route, token, pinned)
                                          for i, route in ((early_id, terra_route), (terra_id, terra_route), (aqua_id, aqua_route)))
                                counts.update(count_coverage(*frames))
                            support = original_results[key]["support"]
                            if counts["terra"] != support["common"] or counts["intended"] != support["intended"]:
                                raise ValueError("Terra masks do not replay on the registered raster")
                            if "support" in independent[key] and counts["aqua"] != independent[key]["support"]["common"]:
                                raise ValueError("Aqua masks do not replay on the independent raster")
                            fraction = (counts["terra"] + counts["fallback"]) / counts["intended"]
                            row = {"status": "eligible" if fraction >= .70 else "below_floor",
                                   "counts": dict(counts), "fraction": fraction,
                                   "terra_eligible": counts["terra"] / counts["intended"] >= .70,
                                   "aqua_eligible": counts["aqua"] / counts["intended"] >= .70}
                        except RasterioIOError:
                            if terra_route.budget_exhausted or aqua_route.budget_exhausted:
                                row["status"] = "range_budget"
                saved["rows"][key] = row
                saved["bytes"] = {"terra": terra_route.bytes, "aqua": aqua_route.bytes}
                write_private_json(checkpoint, saved)
                print(len(saved["rows"]), row["status"], saved["bytes"], flush=True)
    finally:
        socket.getaddrinfo = real_dns
    counts = dict(Counter(row["status"] for row in saved["rows"].values()))
    result = {"outcomes": counts, "gate": counts.get("eligible", 0) >= 12, "bytes": saved["bytes"]}
    write_private_json(OUT / "summary.json", result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    scan()
