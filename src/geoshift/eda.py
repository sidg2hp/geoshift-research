"""Aggregate-only cohort EDA; the private input/summary never enters Git."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import math
import statistics

from .benchmark import cell
from .pilot import PRIVATE, read_config, read_private_json, validate_rows, write_private_json


def coarse_quartiles(values,width):
    """Round interpolated quartiles to public reporting bands, not exact cases."""
    a=sorted(values)
    if len(a)<16:
        raise ValueError("suppress summaries for sparse cohorts")
    result=[]
    for q in (.25,.5,.75):
        i=(len(a)-1)*q
        lo=int(i)
        value=a[lo]+(a[math.ceil(i)]-a[lo])*(i-lo)
        result.append(round(value/width)*width)
    return result


def summarize(rows,with_image):
    groups=defaultdict(list)
    for r in rows:
        groups[r["market"]].append(r)
    result={}
    for m,rs in sorted(groups.items()):
        if len(rs)<16:
            result[m]={"rows":len(rs),"distribution":"suppressed_small_group"}
            continue
        result[m]={"rows":len(rs),"coarse_2km_cells_count":len({cell(r) for r in rs}),
                   "price_quartiles_25000_eur":coarse_quartiles([r["price_eur"] for r in rs],25_000),
                   "floor_area_quartiles_10_m2":coarse_quartiles([r["area_m2"] for r in rs],10),
                   "rooms_median":statistics.median(r["rooms"] for r in rs)}
        if with_image:
            # Keep singleton reasons internally available for debugging, do not
            # attach exact dates, parcel IDs, model rows or coordinates.
            result[m]["image_reason_counts"]=dict(Counter(r.get("image_status","unknown") for r in rs))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--images",action="store_true")
    opts=parser.parse_args()
    fn="sales-with-images.json" if opts.images else "sales.json"
    rows=read_private_json(fn)
    if opts.images:
        from .benchmark import verify_image_export
        verify_image_export(rows, read_private_json("sales.json"), read_private_json("chip-manifest.json"))
    validate_rows(rows,read_config())
    summary=summarize(rows,opts.images)
    context={"status":"development_descriptive_only", "sources_hash":sha256((PRIVATE/fn).read_bytes()).hexdigest(),
             "markets":summary, "cells":"coarse counts; no geometry output or spatial independence claim"}
    write_private_json(PRIVATE/("eda-images.json" if opts.images else "eda-tabular.json"),context)
    for m,value in summary.items():
        print(m,value)
