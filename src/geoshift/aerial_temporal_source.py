"""Acquire and verify the older IGN archive on the frozen aerial lattice."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import aerial
from .aerial_encoder import digest
from .aerial_footprints import MAX_DECODED, MIME_CRS
from .aerial_pilot import CHIP, GRAPH_CAP, RASTER_CAP, TOTAL_CAP, ROOT as RECENT
from .aerial_pilot import cells_for, chip_at, frozen_rows, get_tile, stem
from .imagery import key_for
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "aerial-temporal-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/AERIAL_TEMPORAL_CONTROL.md"
GRAPH = aerial.GRAPH_LAYER.replace("2021-2023", "2016-2020")
GEOMETRY_CAP = 16 * 1024**2
GEOMETRY_TOTAL = 128 * 1024**2
MAX_FEATURES = 32


def records(graph, *, projected=False):
    features = graph["features"]
    if (graph["type"] != "FeatureCollection" or graph["numberMatched"] != len(features)
            or graph["numberReturned"] != len(features)):
        raise ValueError("incomplete or unprojected older flight graph")
    if projected and (graph.get("crs") or {}).get("properties", {}).get("name") not in MIME_CRS:
        raise ValueError("older flight geometry is missing its projected CRS")
    output = {}
    for feature in features:
        identity = feature["id"]
        props = feature["properties"]
        day = date.fromisoformat(props["date_vol"].removesuffix("Z"))
        if (not identity.startswith("graphe_bdortho.") or not identity.rsplit(".", 1)[1].isdigit()
                or identity in output or not 2016 <= day.year <= 2020
                or ("pva" in props and day.year != props["pva"])):
            raise ValueError("invalid older flight identity or date")
        output[identity] = (props["dep"], day, feature.get("geometry"))
    return output


def tile_paths(cell):
    directory = OUT / "tiles" / stem(cell)
    return directory, directory / "raster.png", directory / "graph.json"


def tile_urls(cell):
    return tuple(url.replace("2021-2023", "2016-2020") for url in aerial.service_urls(cell))


def save_tile(cell):
    directory, raster, graph = tile_paths(cell)
    directory.mkdir(parents=True, exist_ok=True)
    receipt = directory / "receipt.json"
    if receipt.exists():
        return
    raster_url, graph_url = tile_urls(cell)
    g = aerial.read_public(graph_url, GRAPH_CAP, "application/json")
    records(json.loads(g))
    r = aerial.read_public(raster_url, RASTER_CAP, "image/png")
    aerial.read_raster(r)
    raster.write_bytes(r)
    graph.write_bytes(g)
    write_private_json(receipt, {"urls": [raster_url, graph_url], "bytes": [len(r), len(g)],
                                 "sha256": [digest(raster), digest(graph)]})


def load_tile(cell):
    directory, raster, graph = tile_paths(cell)
    receipt = json.loads((directory / "receipt.json").read_text())
    if (receipt["urls"] != list(tile_urls(cell))
            or receipt["sha256"] != [digest(raster), digest(graph)]
            or receipt["bytes"] != [raster.stat().st_size, graph.stat().st_size]):
        raise ValueError("older tile receipt changed")
    flights = records(json.loads(graph.read_bytes()))
    return (*aerial.read_raster(raster.read_bytes()),
            max((record[1] for record in flights.values()), default=None)), flights


def geometry_url(identity):
    params = urlencode({"service": "WFS", "version": "2.0.0", "request": "GetFeature",
                        "typeNames": GRAPH, "count": 1, "outputFormat": "application/json",
                        "srsName": aerial.CRS, "resourceID": identity,
                        "propertyName": "dep,date_vol,geom"})
    return "https://data.geopf.fr/wfs/ows?" + params


def read_geometry(body, identity, expected):
    from shapely.geometry import shape

    with gzip.GzipFile(fileobj=BytesIO(body)) as source:
        decoded = source.read(MAX_DECODED + 1)
    if len(decoded) > MAX_DECODED:
        raise ValueError("older geometry exceeds decoded cap")
    inventory = records(json.loads(decoded), projected=True)
    if list(inventory) != [identity] or inventory[identity][:2] != expected:
        raise ValueError("older geometry disagrees with tile inventory")
    polygon = shape(inventory[identity][2])
    if polygon.is_empty or not polygon.is_valid or polygon.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError("invalid older geometry")
    return polygon


def geometry(inventory, download):
    directory = OUT / "geometry"
    directory.mkdir(exist_ok=True)
    if len(inventory) > MAX_FEATURES:
        raise ValueError("older geometry inventory exceeds registered feature cap")
    polygons = {}
    spent = 0
    for identity, expected in sorted(inventory.items()):
        raw = directory / (identity + ".json.gz")
        receipt = directory / (identity + ".receipt.json")
        url = geometry_url(identity)
        if receipt.exists():
            saved = json.loads(receipt.read_text())
            data = raw.read_bytes()
            if saved != {"url": url, "bytes": len(data), "sha256": digest(raw)}:
                raise ValueError("older geometry receipt changed")
        elif download and GEOMETRY_TOTAL - spent >= GEOMETRY_CAP:
            request = Request(url, headers={"Accept-Encoding": "gzip", "User-Agent": "GeoShift-research/0.1"})
            with urlopen(request, timeout=30) as response:
                if (response.geturl() != url or response.headers.get_content_type() != "application/json"
                        or response.headers.get("Content-Encoding") != "gzip"):
                    raise ValueError("unexpected older geometry response")
                data = response.read(GEOMETRY_CAP)
            if not 0 < len(data) < GEOMETRY_CAP:
                raise ValueError("older geometry exceeded per-feature wire cap")
            read_geometry(data, identity, expected)
            raw.write_bytes(data)
            write_private_json(receipt, {"url": url, "bytes": len(data), "sha256": digest(raw)})
        else:
            continue
        spent += len(data)
        if spent > GEOMETRY_TOTAL:
            raise ValueError("older geometry exceeded aggregate wire cap")
        polygons[identity] = read_geometry(data, identity, expected)
        if download:
            print("Verified older polygon", len(polygons), "of", len(inventory), flush=True)
    return polygons, spent


def sources(download=False):
    rows = frozen_rows()
    cells = sorted(set().union(*(cells_for(x, y) for _, x, y in rows)))
    contract = {"cells": [list(cell) for cell in cells], "protocol": digest(PLAN),
                "source": digest(Path(__file__)),
                "pilot": digest(RECENT / "registration.json"),
                "recent_footprints": digest(RECENT / "whole-footprint-audit.json")}
    if len(cells) * (RASTER_CAP + GRAPH_CAP) > TOTAL_CAP:
        raise ValueError("older raster and inventory exceed reserved cap")
    OUT.mkdir(exist_ok=True)
    registration = OUT / "registration.json"
    if download and not registration.exists():
        write_private_json(registration, contract)
    if json.loads(registration.read_text()) != contract:
        raise ValueError("older source registration changed")
    if download:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for _ in pool.map(save_tile, cells):
                pass
        print("Verified older tile inventory", len(cells), flush=True)
    tiles, by_cell, inventory = {}, {}, {}
    for cell in cells:
        tile, flights = load_tile(cell)
        tiles[cell] = tile if tile[2] is not None else None
        by_cell[cell] = sorted(flights)
        for identity, entry in flights.items():
            if inventory.setdefault(identity, entry[:2]) != entry[:2]:
                raise ValueError("older inventory has inconsistent date or department")
    polygons, spent = geometry(inventory, download)
    return rows, tiles, by_cell, inventory, polygons, spent


def audit(download=False):
    import numpy as np
    from shapely.geometry import box
    from shapely.ops import unary_union

    rows, tiles, by_cell, inventory, polygons, spent = sources(download)
    recent_audit = json.loads((RECENT / "whole-footprint-audit.json").read_text())["rows"]
    recent = {cell: get_tile(cell) for cell in tiles}
    counts = defaultdict(Counter)
    paired = []
    outcomes = {}
    for row, x, y in rows:
        key = key_for(row)
        cells = cells_for(x, y)
        ids = set().union(*(by_cell[cell] for cell in cells))
        outcome = {"status": "missing_polygon"}
        if ids and ids <= polygons.keys() and all(tiles[cell] is not None for cell in cells):
            extent = box(*(coordinate * aerial.PIXEL_METRES for coordinate in (x, y, x + CHIP, y + CHIP)))
            covered = unary_union([polygons[i].intersection(extent) for i in sorted(ids)]).covers(extent)
            old_upper = max(inventory[i][1] for i in ids)
            new_upper = max(recent[cell][2] for cell in cells)
            cutoff = date.fromisoformat(row["t0"])
            outcome = {"status": "geometry_gap", "old_upper": old_upper.isoformat(),
                       "recent_upper": new_upper.isoformat()}
            if covered and (not old_upper < new_upper < cutoff or recent_audit[key] != "whole_footprint"):
                outcome["status"] = "unverified_date"
            elif covered:
                older, old_state = chip_at(x, y, cutoff, tiles)
                newer, new_state = chip_at(x, y, cutoff, recent)
                outcome["status"] = "insufficient_common_pixels"
                if old_state == new_state == "eligible":
                    common = np.isfinite(older[0]) & np.isfinite(newer[0])
                    outcome["common_valid"] = float(common.mean())
                    if common.mean() >= 0.99:
                        outcome["status"] = "paired"
                        older[:, ~common] = np.nan
                        newer[:, ~common] = np.nan
                        row = {**row, "x": x, "y": y, "latest": new_upper}
                        paired.append((row, older, newer))
        outcomes[key] = outcome
        counts[row["market"]][outcome["status"]] += 1
    summary = {"by_commune": counts, "older_flight_inventory": len(inventory),
               "verified_older_polygons": len(polygons), "geometry_bytes": spent,
               "paired_cells": {market: len({(r["x"] // aerial.PIXELS, r["y"] // aerial.PIXELS)
                                             for r, _, _ in paired if r["market"] == market})
                                for market in counts},
               "tile_bytes": [sum(tile_paths(cell)[i].stat().st_size for cell in tiles) for i in (1, 2)]}
    write_private_json(OUT / "audit.json", {**summary, "rows": outcomes})
    return summary, paired


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("acquire", "verify"))
    print(json.dumps(audit(parser.parse_args().mode == "acquire")[0], sort_keys=True))
