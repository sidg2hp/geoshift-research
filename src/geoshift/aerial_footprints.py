"""Replay complete IGN flight polygon receipts against fixed aerial chips."""
import argparse
from collections import Counter
from datetime import date
import gzip
import hashlib
import json
from pathlib import Path

from .aerial import CRS, GRAPH_LAYER, MAX_FLIGHT, MIN_FLIGHT, PIXEL_METRES, flight_dates
from .aerial_pilot import CHIP, ROOT as PILOT, cells_for, frozen_rows, stem
from .imagery import key_for
from .pilot import write_private_json

MIME_CRS = {"urn:ogc:def:crs:EPSG::2154", CRS}
MAX_DECODED = 96 * 1024**2


def parse_archive(path):
    from shapely.geometry import shape

    with gzip.open(path, "rb") as stream:
        data = stream.read(MAX_DECODED + 1)
    if len(data) > MAX_DECODED:
        raise ValueError("decoded flight graph exceeded bound")
    graph = json.loads(data)
    nodes = graph.get("features")
    if (graph.get("type") != "FeatureCollection" or graph.get("crs",{}).get(
            "properties",{}).get("name") not in MIME_CRS or not isinstance(nodes,list)
            or graph.get("numberMatched") != len(nodes) or graph.get("numberReturned") != len(nodes)):
        raise ValueError("incomplete or unprojected flight graph")
    output = {}
    for f in nodes:
        identity = f["id"]
        if identity in output or not identity.startswith("graphe_bdortho."):
            raise ValueError("duplicate or unexpected flight feature ID")
        props = f["properties"]
        day = date.fromisoformat(props["date_vol"].removesuffix("Z"))
        polygon = shape(f["geometry"])
        if (not MIN_FLIGHT <= day <= MAX_FLIGHT or not polygon.is_valid
                or polygon.geom_type not in ("Polygon","MultiPolygon") or polygon.is_empty):
            raise ValueError("invalid projected flight footprint")
        output[identity] = (props["dep"], day, polygon)
    return output


def audit(paths):
    from shapely.geometry import box
    from shapely.ops import unary_union

    polygons = {}
    for path in paths:
        addition = parse_archive(path)
        for identity, entry in addition.items():
            already = polygons.get(identity)
            if already is not None and (already[:2]!=entry[:2] or not already[2].equals_exact(entry[2],0)):
                raise ValueError("flight geometry changed across receipts")
        polygons.update(addition)
    rows = frozen_rows()
    result = {}
    cache = {}
    for row,x,y in rows:
        id_ = key_for(row)
        seen = {}
        latest = date.min
        for cell in cells_for(x,y):
            if cell not in cache:
                folder = PILOT / "tiles" / stem(cell)
                if not (folder/"receipt.json").exists():
                    cache[cell] = None
                else:
                    receipt = json.loads((folder/"receipt.json").read_text())
                    body = (folder/"graph.geojson").read_bytes()
                    if hashlib.sha256(body).hexdigest() != receipt["graph_sha256"]:
                        raise ValueError("coarse date receipt missing or changed")
                    g = json.loads(body)
                    dates = flight_dates(g)
                    cache[cell] = [(f["id"],f["properties"]["dep"],day) for f,day in zip(g["features"],dates)]
            records = cache[cell]
            if not records:
                result[id_] = "no_tile_graph"
                break
            for identity,department,day in records:
                full = polygons.get(identity)
                if full is None:
                    result[id_] = "missing_polygon"
                    break
                if full[:2] != (department,day):
                    raise ValueError("geometry and coarse graph dates do not agree")
                seen[identity] = full[2]
                latest = max(latest,day)
            if id_ in result:
                break
        if id_ in result:
            continue
        if latest >= date.fromisoformat(row["t0"]):
            result[id_] = "not_presale"
            continue
        footprint = box(x*PIXEL_METRES,y*PIXEL_METRES,(x+CHIP)*PIXEL_METRES,(y+CHIP)*PIXEL_METRES)
        covers = unary_union([polygon.intersection(footprint) for polygon in seen.values()
                               if polygon.intersects(footprint)]).covers(footprint)
        result[id_] = "whole_footprint" if covers else "geometry_gap"
    counts = {}
    for row,_,_ in rows:
        counts.setdefault(row["market"],Counter())[result[key_for(row)]]+=1
    summary = {"by_commune":counts,"polygon_count":len(polygons),"graph":GRAPH_LAYER,
               "graph_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
    write_private_json(PILOT/"whole-footprint-audit.json",{**summary,"rows":result})
    print(json.dumps(summary,sort_keys=True))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path,nargs="+")
    audit(p.parse_args().archive)
