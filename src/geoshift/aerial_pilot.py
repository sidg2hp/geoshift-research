"""Preregistered development-only IGN aerial opportunity pilot."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
import hashlib
import json
import math
from pathlib import Path

from . import aerial
from .benchmark import cross_geo, macro, metrics, model_prediction, tabular
from .composite_roster import frozen_cohort, signature
from .imagery import key_for
from .pilot import PRIVATE, read_private_json, write_private_json
from .qa_diagnostic import accepted_subset

ROOT = PRIVATE / "aerial-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/AERIAL_DEVELOPMENT_PILOT.md"
RASTER_CAP = 1536 * 1024
GRAPH_CAP = 256 * 1024
TOTAL_CAP = 64 * 1024**2
CHIP = 32
MIN_VALID = 0.99


def frozen_rows():
    from rasterio.warp import transform

    _, rows, roster = frozen_cohort()
    accepted = accepted_subset(roster, rows, read_private_json("composite-v1/audit.json"))
    if len(accepted) != 48 or set(Counter(row["market"] for row in accepted).values()) != {16}:
        raise ValueError("expected 48 audited development rows over three communes")
    xs, ys = transform("EPSG:4326", aerial.CRS, [r["longitude"] for r in accepted],
                       [r["latitude"] for r in accepted])
    return [(row, math.floor(x / aerial.PIXEL_METRES) - CHIP // 2,
             math.floor(y / aerial.PIXEL_METRES) - CHIP // 2)
            for row, x, y in zip(accepted, xs, ys)]


def cells_for(x, y):
    last = CHIP - 1
    return {(i // aerial.PIXELS, j // aerial.PIXELS) for i in (x, x + last)
            for j in (y, y + last)}


def contract():
    rows = frozen_rows()
    cells = sorted(set().union(*(cells_for(x, y) for _, x, y in rows)))
    if len(cells) * (RASTER_CAP + GRAPH_CAP) > TOTAL_CAP:
        # Bound dispatch by the budget even when every response uses its cap.
        # Raster and JSON limits are fixed before any request.
        raise ValueError("cell roster exceeds the fixed acquisition envelope")
    source = PRIVATE / "composite-v1"
    return {"rows_sha256": signature(rows), "cells": [list(c) for c in cells],
            "audit_sha256": hashlib.sha256((source / "audit.json").read_bytes()).hexdigest(),
            "protocol_sha256": hashlib.sha256(PLAN.read_bytes()).hexdigest(),
            "files_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in (Path(__file__), Path(aerial.__file__),
                                       Path(__file__).with_name("benchmark.py"))},
            "reference_receipts_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in sorted((PRIVATE.parent / "ign-source-audit" / "reference-lattice").glob("*.json"))}}


def stem(cell):
    return "_".join(map(str,cell))


def acquisition(cell):
    rurl, gurl = aerial.service_urls(cell)
    graph = aerial.read_public(gurl, GRAPH_CAP, "application/json")
    raster = aerial.read_public(rurl, RASTER_CAP, "image/png")
    record = aerial.tile_record(cell, raster, graph)
    p = ROOT / "tiles" / stem(cell)
    p.mkdir(exist_ok=True)
    (p / "raster.png").write_bytes(raster)
    (p / "graph.geojson").write_bytes(graph)
    write_private_json(p / "receipt.json", {**record, "requests": [rurl, gurl],
                                            "bytes": [len(raster),len(graph)]})
    return record


def get_tile(cell):
    p = ROOT / "tiles" / stem(cell)
    raster = (p / "raster.png").read_bytes()
    graph = (p / "graph.geojson").read_bytes()
    stored = json.loads((p / "receipt.json").read_text())
    record = aerial.tile_record(cell,raster,graph)
    if any(stored[k] != v for k, v in record.items()):
        raise ValueError("cached IGN tile drift")
    if record["latest_flight"] is None:
        return None
    data, mask = aerial.read_raster(raster)
    return data, mask, date.fromisoformat(record["latest_flight"])


def chip_at(x,y,cutoff,tiles):
    import numpy as np

    image = np.empty((3,CHIP,CHIP),dtype=np.float64)
    keep = np.empty((CHIP,CHIP),dtype=bool)
    side = aerial.PIXELS
    dx = np.arange(x,x+CHIP)
    dy = np.arange(y+CHIP-1,y-1,-1)
    for cell in cells_for(x,y):
        tile = tiles.get(cell)
        if tile is None:
            return None,"unverified_tile"
        rgb, valid, latest = tile
        if latest >= cutoff:
            return None,"not_presale"
        cx,cy = cell
        i = np.flatnonzero(dx//side == cx)
        j = np.flatnonzero(dy//side == cy)
        col = dx[i] % side
        row = side - 1 - dy[j] % side
        image[:, j[:,None], i] = rgb[:,row[:,None],col]
        keep[np.ix_(j,i)] = valid[np.ix_(row,col)]
    if keep.mean() < MIN_VALID:
        return None,"invalid_pixels"
    image[:, ~keep] = np.nan
    return image,"eligible"


def image_features(image):
    import numpy as np

    a = image.astype(np.float64)/255
    inner = np.zeros((CHIP,CHIP),dtype=bool)
    inner[CHIP//4:3*CHIP//4,CHIP//4:3*CHIP//4] = True
    features = []
    for mask in (inner,~inner):
        for band in a:
            features.extend((float(np.nanmean(band[mask])),float(np.nanstd(band[mask]))))
    luma = np.einsum("i,ijk->jk",np.array((0.2126,0.7152,0.0722)),a)
    for axis in (0,1):
        differences = np.abs(np.diff(luma,axis=axis))
        features.extend((float(np.nanmean(differences)),float(np.nanstd(differences))))
    return features


def matched_shuffle(rows):
    """Deterministic matched, nonoverlapping within-commune image reassignment."""
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    assigned = {}
    for market in sorted({r["market"] for r in rows}):
        group = [r for r in rows if r["market"] == market]
        costs = np.full((len(group),len(group)),np.inf)
        for i, row in enumerate(group):
            for j, donor in enumerate(group):
                distance = math.hypot(row["x"]-donor["x"],row["y"]-donor["y"])*aerial.PIXEL_METRES
                days = abs((date.fromisoformat(row["sale_day"])-date.fromisoformat(donor["sale_day"])).days)
                if distance >= 200 and row["latest"].year == donor["latest"].year:
                    costs[i,j] = distance + 10*days
        try:
            left,right = linear_sum_assignment(costs)
        except ValueError:
            return None
        assigned.update({key_for(group[i]):group[j]["summary"] for i,j in zip(left,right)})
    return assigned


def score(rows,eligible):
    shuffled = matched_shuffle(eligible)
    selected = {r["market"] for r in rows}
    matched, all_sales = {}, {}
    for market in sorted(selected):
        train,test = cross_geo(eligible,market)
        base = model_prediction(train,test,tabular)
        fused = model_prediction(train,test,lambda r: [*tabular(r),*r["summary"]])
        matched[market] = {"anchor":metrics(test,base),"fused":metrics(test,fused)}
        if shuffled is not None:
            place = model_prediction(train,test,lambda r: [*tabular(r),*shuffled[key_for(r)]])
            matched[market]["shuffled"] = metrics(test,place)
        train_all,test_all = cross_geo(rows,market)
        base_all = model_prediction(train_all,test_all,tabular)
        by_key = {key_for(r):v for r,v in zip(test,fused)}
        routed = [by_key.get(key_for(r),value) for r,value in zip(test_all,base_all)]
        all_sales[market] = {"anchor":metrics(test_all,base_all),"image_fallback":metrics(test_all,routed)}
    return {"matched":matched,"matched_macro":macro(matched),"all_sales":all_sales,
            "all_sales_macro":macro(all_sales),"matched_shuffle_available":shuffled is not None}


def collect(saved):
    (ROOT/"tiles").mkdir(exist_ok=True)
    failures = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {pool.submit(acquisition,tuple(c)):c for c in saved["cells"]}
        for j in as_completed(jobs):
            try:
                j.result()
            except (ValueError, OSError, KeyError) as exc:
                failures.append({"cell":jobs[j],"reason":type(exc).__name__})
    write_private_json(ROOT/"tile-status.json",{"failed":failures,"requested":len(jobs)})
    summarize(saved)


def summarize(saved):
    from urllib.error import URLError

    rows = frozen_rows()
    tiles = {}
    for c in saved["cells"]:
        try:
            tiles[tuple(c)] = get_tile(tuple(c))
        except (ValueError, OSError, URLError, KeyError):
            pass
    eligible = []
    counts = {market:Counter() for market in sorted({r["market"] for r,_,_ in rows})}
    blocks = {market:set() for market in counts}
    private = {}
    for row,x,y in rows:
        data,state = chip_at(x,y,date.fromisoformat(row["t0"]),tiles)
        counts[row["market"]][state] += 1
        private[key_for(row)] = {"state":state}
        if data is not None:
            latest = max(tiles[cell][2] for cell in cells_for(x,y))
            features = image_features(data)
            eligible.append({**row,"x":x,"y":y,"latest":latest,"summary":features})
            private[key_for(row)].update(max_flight=latest.isoformat(),features=features)
            blocks[row["market"]].add(((x+CHIP//2)//aerial.PIXELS,(y+CHIP//2)//aerial.PIXELS))
    complete = all("unverified_tile" not in count for count in counts.values())
    gate = complete and all(counts[m]["eligible"]>=12 and len(blocks[m])>=4 for m in counts)
    result = {"counts":counts,"eligible_cells":{m:len(v) for m,v in blocks.items()},
              "tiles_observed":len(tiles),"tiles_planned":len(saved["cells"]),
              "complete":complete,"score_gate":gate,"date_evidence":"coarse_archive_graph_upper_bound"}
    if gate:
        result["scores"] = score([r for r,_,_ in rows],eligible)
    write_private_json(ROOT/"eligibility.json",private)
    write_private_json(ROOT/"summary.json",result)
    print(json.dumps(result,sort_keys=True),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("register","acquire","summarize"))
    args=p.parse_args()
    expected=contract()
    if args.mode=="register":
        reference = PRIVATE.parent/"ign-source-audit"/"reference-lattice"
        for name in ("nantes","bordeaux","toulouse","open_water_control"):
            report=json.loads((reference/(name+".json")).read_text())
            check=aerial.tile_record(tuple(report["cell"]),(reference/(name+".png")).read_bytes(),
                                      (reference/(name+".geojson")).read_bytes())
            if any(report[k]!=v for k,v in check.items()):
                raise ValueError("public IGN reference digest drift")
            if name=="open_water_control":
                if check["valid_pixels"] or check["graph_features"]:
                    raise ValueError("public off-footprint control not correctly masked")
            elif check["valid_pixels"]/check["pixel_count"] < MIN_VALID or not check["latest_flight"]:
                raise ValueError("valid public reference did not pass archive rules")
        ROOT.mkdir()
        write_private_json(ROOT/"registration.json",{"contract":expected,
                            "registered_utc":datetime.now(timezone.utc).isoformat()})
        print("Registered",len(expected["cells"]),"public 2 km tiles.")
    else:
        saved=read_private_json(ROOT.name+"/registration.json")["contract"]
        if saved!=expected:
            raise ValueError("registered aerial pilot inputs changed")
        if args.mode=="acquire":
            with (ROOT/"started").open("x") as marker:
                marker.write("one acquisition pass\n")
            collect(saved)
        else:
            summarize(saved)


if __name__=="__main__":
    main()
