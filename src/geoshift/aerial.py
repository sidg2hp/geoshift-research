"""Local acquisition and provenance of historical IGN aerial map tiles."""
from datetime import date
from hashlib import sha256
from math import floor, isfinite
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import json

CRS = "EPSG:2154"
TILE_METRES = 2000
PIXEL_METRES = 4
PIXELS = TILE_METRES // PIXEL_METRES
RASTER_LAYER = "ORTHOIMAGERY.ORTHOPHOTOS2021-2023"
GRAPH_LAYER = "ORTHOIMAGERY.ORTHOPHOTOS.GRAPHE.2021-2023:graphe_bdortho"
MAX_FLIGHT = date(2023, 12, 31)
MIN_FLIGHT = date(2021, 1, 1)


def cell_of(x, y):
    return floor(x / TILE_METRES), floor(y / TILE_METRES)


def cell_bounds(cell):
    x, y = (i * TILE_METRES for i in cell)
    return x, y, x + TILE_METRES, y + TILE_METRES


def service_urls(cell, *, png_pixels=PIXELS):
    bounds = ",".join(map(str, cell_bounds(cell)))
    map_query = urlencode({"SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
                           "LAYERS": RASTER_LAYER, "STYLES": "", "CRS": CRS, "BBOX": bounds,
                           "WIDTH": png_pixels, "HEIGHT": png_pixels, "FORMAT": "image/png",
                           "TRANSPARENT": "TRUE"})
    graph_query = urlencode({"service": "WFS", "version": "2.0.0", "request": "GetFeature",
                             "typeNames": GRAPH_LAYER, "count": 100,
                             "outputFormat": "application/json", "srsName": CRS,
                             "bbox": bounds + "," + CRS, "propertyName": "dep,pva,date_vol"})
    return ("https://data.geopf.fr/wms-r/wms?" + map_query,
            "https://data.geopf.fr/wfs/ows?" + graph_query)


def read_public(url, limit, mime):
    req = Request(url, headers={"Accept-Encoding": "identity", "User-Agent": "GeoShift-research/0.1"})
    with urlopen(req, timeout=20) as response:
        parsed = urlsplit(response.geturl())
        if parsed.scheme != "https" or parsed.netloc != "data.geopf.fr" or response.geturl() != url:
            raise ValueError("unexpected IGN response origin")
        if response.headers.get_content_type() != mime:
            raise ValueError("unexpected IGN response format")
        body = response.read(limit + 1)
    if not 0 < len(body) <= limit:
        raise ValueError("empty IGN response or per-object byte cap")
    return body


def flight_dates(graph, *, require_geometry=False):
    features = graph.get("features")
    if (graph.get("type") != "FeatureCollection" or not isinstance(features, list)
            or graph.get("numberMatched") != len(features)
            or graph.get("numberReturned") != len(features)):
        raise ValueError("incomplete IGN mosaic graph")
    seen = set()
    dates = []
    for f in features:
        if not f.get("id") or f["id"] in seen:
            raise ValueError("missing or duplicate IGN flight feature ID")
        seen.add(f["id"])
        values = f["properties"]
        value = values["date_vol"]
        if not isinstance(value, str):
            raise ValueError("missing IGN flight date")
        day = date.fromisoformat(value.removesuffix("Z"))
        if not MIN_FLIGHT <= day <= MAX_FLIGHT or day.year != values["pva"]:
            raise ValueError("flight outside the named IGN archive vintage")
        if require_geometry and (f.get("geometry") or {}).get("type") not in ("Polygon", "MultiPolygon"):
            raise ValueError("missing IGN polygon geometry")
        dates.append(day)
    return dates


def read_raster(body, size=PIXELS):
    import numpy as np
    from rasterio.enums import ColorInterp
    from rasterio.io import MemoryFile
    from warnings import catch_warnings, simplefilter
    from rasterio.errors import NotGeoreferencedWarning

    with catch_warnings():
        # The WMS request, rather than the PNG container, carries the grid.
        simplefilter("ignore", NotGeoreferencedWarning)
        with MemoryFile(body) as file, file.open() as dataset:
            rgb = (ColorInterp.red, ColorInterp.green, ColorInterp.blue)
            rgba = (*rgb, ColorInterp.alpha)
            if (dataset.driver != "PNG" or dataset.shape != (size, size)
                    or dataset.colorinterp not in (rgb, rgba) or set(dataset.dtypes) != {"uint8"}):
                raise ValueError("unexpected IGN raster dimensions or channel encoding")
            data = dataset.read()
    # The actual off-footprint IGN control returned a white RGB image
    # despite requesting transparency. Reject both monochrome fill values.
    valid = np.any(data[:3] != 0, axis=0) & np.any(data[:3] != 255, axis=0)
    if data.shape[0] == 4:
        valid &= data[3] == 255
    return data[:3], valid


def tile_record(cell, raster_body, graph_body):
    graph = json.loads(graph_body)
    dates = flight_dates(graph)
    _, valid = read_raster(raster_body)
    return {"cell": list(cell), "grid_bounds": list(cell_bounds(cell)),
            "raster_sha256": sha256(raster_body).hexdigest(),
            "graph_sha256": sha256(graph_body).hexdigest(),
            "graph_features": len(dates), "latest_flight": max(dates).isoformat() if dates else None,
            "valid_pixels": int(valid.sum()), "pixel_count": int(valid.size)}


def rect_fully_dated(features, bounds, cutoff):
    """Check the continuous chip footprint against a complete projected graph."""
    from shapely.geometry import box, shape
    from shapely.ops import unary_union

    if len(bounds) != 4 or not all(isfinite(v) for v in bounds) or not (
            bounds[0] < bounds[2] and bounds[1] < bounds[3]):
        raise ValueError("invalid public reference bounds")
    footprint = box(*bounds)
    covering = []
    for feature, day in features:
        geom = shape(feature["geometry"])
        if not geom.is_valid or geom.is_empty:
            raise ValueError("invalid IGN mosaic-graph geometry")
        if not geom.intersects(footprint):
            continue
        if day >= cutoff:
            return False
        covering.append(geom.intersection(footprint))
    return unary_union(covering).covers(footprint)
