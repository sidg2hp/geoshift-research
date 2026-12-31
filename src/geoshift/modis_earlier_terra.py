"""Outcome-blind coverage recovery using the previous Terra composite."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from urllib.request import urlopen

from . import modis_extended_pixels as original
from . import modis_panel_preflight as metadata
from . import modis_pixel_panel as panel
from .modis_cog_transport import ModisRanges
from .modis_established_inputs import boundaries
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-earlier-terra-support-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_EARLIER_TERRA_SUPPORT.md"
CAP = 96 * 1024**2


def affected():
    result = json.loads((original.OUT / "summary.json").read_bytes())
    if result["gate"]:
        return {}
    choices = {}
    for y, season in result["seasons"].items():
        failing = {s for s, counts in season["by_state"].items() if counts.get("eligible", 0) < 12}
        rows = json.loads((original.OUT / f"{y}.json").read_bytes())["results"]
        chosen = {}
        for key, row in rows.items():
            if metadata.STATES[key[:2]] not in failing or row["status"] != "below_floor":
                continue
            tiles = row["support"]["tiles"].values()
            early, late = (sum(t[phase]["good"] for t in tiles) for phase in ("early", "late"))
            chosen[key] = 0 if early < late else 1
        if chosen:
            choices[int(y)] = chosen
    return choices


def register(choices, source):
    path = OUT / "registration.json"
    identity = {"protocol": panel.digest(PLAN), "code": panel.digest(Path(__file__)),
                "summary": panel.digest(original.OUT / "summary.json"), "source": source,
                "choices": choices, "budget_per_year": CAP}
    identity = json.loads(json.dumps(identity))
    if not path.exists():
        write_private_json(path, identity)
    if identity != json.loads(path.read_bytes()):
        raise ValueError("earlier window protocol changed")


def archive_candidates(year, phases, envelope):
    from shapely.ops import unary_union

    bounds = unary_union(envelope).bounds
    products = {}
    for phase in phases:
        doy = (129, 161)[phase]
        start = date(year, 1, 1) + timedelta(days=doy - 1)
        products[phase] = metadata.selected_items(metadata.archive(start, bounds), start)
    return products


def replacement(mapping, original_items, candidates, phase):
    active = dict(original_items)
    updated = dict(mapping)
    ids = list(mapping["items"])
    n = len(mapping["tiles"])
    for i, tile in enumerate(mapping["tiles"]):
        if tile not in candidates:
            return None
        new, grid, _ = candidates[tile]
        old = original_items[ids[phase * n + i]]
        old_transform = old["properties"]["proj:transform"][:6]
        if any(abs(float(a) - float(b)) > 1e-6 for a, b in zip(old_transform, tuple(grid)[:6])):
            return None
        active[new["id"]] = new
        ids[phase * n + i] = new["id"]
    updated["items"] = ids
    return updated, active


def scan_year(year, choices, original_plan, projected, pinned, token):
    import rasterio
    from rasterio.crs import CRS
    from rasterio.errors import RasterioIOError

    geographic, _ = boundaries(set(choices))
    alternates = archive_candidates(year, set(choices.values()), list(geographic.values()))
    items, mappings = original_plan
    target = datetime(year, 7, 25, tzinfo=timezone.utc).isoformat()
    path = OUT / f"{year}.json"
    saved = json.loads(path.read_bytes()) if path.exists() else {"rows": {}, "reserved_bytes": 0}
    output = saved["rows"]
    environment = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
                   "GDAL_HTTP_TIMEOUT": "38", "GDAL_HTTP_MAX_RETRY": "0", "VSI_CACHE": "FALSE"}
    crs = CRS.from_string(metadata.SUN)
    with ModisRanges(CAP) as proxy, rasterio.Env(**environment):
        proxy.bytes = saved["reserved_bytes"]
        for key, phase in sorted(choices.items()):
            if key in output:
                continue
            choice = replacement(mappings[key], items, alternates[phase], phase)
            row = {"phase": phase, "status": "alternate_footprint_unresolved"}
            if choice is not None:
                mapping, current = choice
                for item in mapping["items"]:
                    for layer in metadata.LAYERS:
                        href = metadata.asset_url(current[item]["assets"][layer])
                        if href not in pinned:
                            pinned[href] = metadata.timely_headers(href, token)
                urls = [current[i]["assets"][layer]["href"] for i in mapping["items"] for layer in metadata.LAYERS]
                if any(pinned[href] is None for href in urls):
                    row["status"] = "alternate_header_unresolved"
                elif any(pinned[href]["modified_utc"] >= target for href in urls):
                    row["status"] = "late_archive_asset"
                else:
                    try:
                        row.update(panel.metrics(mapping, current, projected[key], crs, proxy, token, pinned))
                    except RasterioIOError:
                        row["status"] = "range_budget" if proxy.budget_exhausted else "range_unresolved"
            output[key] = row
            write_private_json(path, {"rows": output, "reserved_bytes": proxy.bytes})
            print(year, metadata.STATES[key[:2]], row["status"], proxy.bytes, flush=True)
    return {"attempted": len(output), "statuses": dict(Counter(row["status"] for row in output.values())),
            "reserved_bytes": proxy.bytes}


def main():
    metadata.STATES.update(original.ADDED)
    choices = affected()
    if not choices:
        print("No eligible recovery group under the registered condition")
        return
    source, projected, by_year, pinned = original.design()
    if source != json.loads((original.OUT / "registration.json").read_bytes()):
        raise ValueError("original source registration changed")
    register(choices, source)
    metadata.OUT = OUT
    (OUT / "headers").mkdir(exist_ok=True)
    with urlopen(f"{metadata.API}/api/sas/v1/token/{metadata.ACCOUNT}/{metadata.CONTAINER}", timeout=25) as response:
        token = json.load(response)["token"]
    results = {year: scan_year(year, chosen, by_year[year], projected, pinned, token)
               for year, chosen in sorted(choices.items())}
    write_private_json(OUT / "summary.json", results)
    print(json.dumps(results, sort_keys=True))


if __name__ == "__main__":
    main()
