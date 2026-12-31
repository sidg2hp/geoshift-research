"""Bounded public Sentinel-2 C1 COG ingest for the private development pilot."""
from __future__ import annotations

import argparse
import calendar
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import threading
import time
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen

from .pilot import PRIVATE, eligible_scene, read_config, read_private_json, utc_datetime, validate_rows, write_private_json

STAC = "https://earth-search.aws.element84.com/v1/search"
COLLECTION = "sentinel-2-c1-l2a"
COG_HOST = "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com"
BANDS=("red","green","blue","nir")
ASSETS=(*BANDS,"scl")
SIZE=64
MAX_ASSET_REQUEST=8*1024*1024
MAX_TOTAL_ASSET=384*1024*1024
MAX_CATALOG_BYTES=64*1024*1024
MIN_VALID=.93
MIN_CLEAR=.60

class ImageReject(Exception):
    """A known engineering/QC rejection; do not log coordinates or provider URLs."""


def band_metadata(item,k):
    a=item["assets"][k]
    url=urlsplit(a["href"])
    if url.scheme!="https" or url.hostname!=COG_HOST or url.username or url.password or url.query or url.fragment:
        raise ImageReject("asset_origin_not_allowlisted")
    bands=a.get("raster:bands",[])
    if len(bands)!=1 or bands[0].get("nodata")!=0 or bands[0].get("spatial_resolution")!=(20 if k=="scl" else 10):
        raise ImageReject("invalid_asset_metadata")
    b=bands[0]
    if k!="scl" and ("scale" not in b or "offset" not in b
        or not math.isfinite(b["offset"]) or not math.isfinite(b["scale"]) or b["scale"]<=0):
        raise ImageReject("missing_scale_or_offset")
    return a["href"],b


def key_for(row):
    return hashlib.sha256(("geoshift-local-chip-v1:"+row["sale_id"]).encode()).hexdigest()


class ScanProxy:
    """Hard byte-budget and allowlisted range-only transport for GDAL.

    Only local requests for registered, public asset objects are allowed. HEAD
    has no body; unauthorized redirects and whole-object GETs fail closed.
    """

    def __init__(self,budget,*,pin_objects=False):
        self.budget,self.bytes,self.lock=budget,0,threading.Lock()
        self.assets={}
        self.fatal_status=None
        self.budget_exhausted=False
        self.versions={}
        self.expected_sizes={}
        parent=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def do_HEAD(self):
                self.proxy(head=True)
            def do_GET(self):
                self.proxy(head=False)
            def proxy(self,head):
                if parent.fatal_status is not None:
                    return self.send_error(503,"provider access stopped")
                url=parent.assets.get(self.path)
                rg=self.headers.get("Range")
                if url is None or (not head and not re.fullmatch(r"bytes=\d+-\d+",rg or "")):
                    return self.send_error(416,"range required")
                if not head:
                    a,b=map(int,rg[6:].split("-"))
                    want=b-a+1
                    with parent.lock:
                        if parent.bytes+want>parent.budget:
                            parent.budget_exhausted=True
                            return self.send_error(416,"remote byte budget")
                        if not 0<want<=MAX_ASSET_REQUEST:
                            return self.send_error(416,"remote byte budget")
                        # Reserve the maximum requested bytes even on downstream failure.
                        parent.bytes+=want
                try:
                    headers = {} if head else {"Range":rg}
                    with parent.lock:
                        version = parent.versions.get(url)
                    if pin_objects and version:
                        headers["If-Match"] = version
                    req=Request(url,method=("HEAD" if head else "GET"),headers=headers)
                    with urlopen(req,timeout=22) as response:
                        if response.geturl()!=url or response.status!=(200 if head else 206):
                            return self.send_error(502,"invalid range source")
                        length=int(response.headers["Content-Length"])
                        if not head and (length>want or length<=0 or response.headers.get("Content-Range") is None):
                            return self.send_error(502,"invalid range length")
                        if pin_objects:
                            size = parent.expected_sizes[url]
                            etag = response.headers.get("ETag")
                            end = min(b, size-1) if not head else None
                            if (not etag or etag.startswith("W/") or
                                    (head and length != size) or
                                    (not head and (length != end-a+1 or
                                     response.headers["Content-Range"] != f"bytes {a}-{end}/{size}"))):
                                return self.send_error(502,"unverified object version or range")
                            with parent.lock:
                                if parent.versions.setdefault(url, etag) != etag:
                                    return self.send_error(502,"object version changed")
                        self.send_response(response.status)
                        for f in ("Content-Length","Content-Range","Accept-Ranges","Content-Type"):
                            if response.headers.get(f):
                                self.send_header(f,response.headers[f])
                        self.end_headers()
                        remaining=0 if head else length
                        while remaining:
                            # Stream inside the reserved range. Returning headers
                            # immediately also avoids a spurious client timeout.
                            chunk=response.read(min(remaining,64*1024))
                            if not chunk:
                                self.close_connection=True
                                return
                            self.wfile.write(chunk)
                            remaining-=len(chunk)
                except (BrokenPipeError,ConnectionResetError):
                    self.close_connection=True
                except HTTPError as exc:
                    if exc.code in (403,429):
                        parent.fatal_status=exc.code
                    try:
                        return self.send_error(502,"public COG status failure")
                    except (BrokenPipeError,ConnectionResetError):
                        self.close_connection=True
                except (OSError,ValueError,KeyError):
                    try:
                        return self.send_error(502,"public COG read failed")
                    except (BrokenPipeError,ConnectionResetError):
                        self.close_connection=True
        self.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)

    def __enter__(self):
        self.thread.start()
        return self
    def __exit__(self,*_):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def register(self,url,*,size=None):
        if urlsplit(url).hostname != COG_HOST:
            raise ImageReject("asset_origin_not_allowlisted")
        key="/"+hashlib.sha256(url.encode()).hexdigest()+".tif"
        if size is not None:
            if type(size) is not int or size <= 0 or self.expected_sizes.setdefault(url,size) != size:
                raise ImageReject("conflicting_cog_object_size")
        self.assets[key]=url
        return "http://127.0.0.1:"+str(self.server.server_port)+key


def get_month(market,month,city,cache,*,save_page=None):
    key=market,month.year,month.month
    if key not in cache:
        stop=calendar.monthrange(month.year,month.month)[1]
        q=urlencode({"collections":COLLECTION,"bbox":",".join(str(x) for x in city["bounds"]),
            "datetime":month.strftime("%Y-%m-01T00:00:00Z")+"/"+month.strftime("%Y-%m-")+f"{stop:02d}T23:59:59Z",
            "limit":100},safe=",:/")
        url=STAC+"?"+q
        original=parse_qs(q)
        values=[]
        for page in range(4):
            req=Request(url,headers={"User-Agent":"GeoShift-development-pilot/0.2"})
            with urlopen(req,timeout=25) as h:
                u=urlsplit(h.geturl())
                if u.scheme!="https" or u.hostname!="earth-search.aws.element84.com" or u.path!="/v1/search":
                    raise ImageReject("catalog_redirect")
                remaining=MAX_CATALOG_BYTES-cache.get("_reserved",0)
                if remaining<=1:
                    raise ImageReject("catalog_overall_byte_budget")
                page_limit=min(4_000_000,remaining-1)
                data=h.read(page_limit+1)
            cache["_reserved"]=cache.get("_reserved",0)+len(data)
            if len(data)>page_limit:
                raise ImageReject("catalog_response_over_budget")
            if save_page is not None:
                save_page(key,page,url,data)
            j=json.loads(data)
            values.extend(j["features"])
            matched=j.get("context",{}).get("matched")
            if isinstance(matched,int) and len(values)==matched:
                break
            nxt=next((l for l in j.get("links",[]) if l.get("rel")=="next"),None)
            if nxt is None:
                if isinstance(matched,int) and len(values)!=matched:
                    raise ImageReject("catalog_inconsistent_match_count")
                break
            url=nxt["href"]
            u=urlsplit(url)
            params=parse_qs(u.query)
            if (nxt.get("method","GET")!="GET" or u.scheme!="https" or u.hostname!="earth-search.aws.element84.com"
                or u.path!="/v1/search" or any(params.get(x)!=v for x,v in original.items())
                or set(params)-set(original)-{"next"}):
                raise ImageReject("catalog_next_out_of_cohort")
        else:
            raise ImageReject("catalog_page_budget")
        ids=[v["id"] for v in values]
        if len(ids)!=len(set(ids)):
            raise ImageReject("catalog_duplicate_item")
        cache[key]=values
    return cache[key]


def supports_native_chip(row,item,k):
    """Check full asset metadata footprints before selecting a scene."""
    from affine import Affine
    from rasterio.warp import transform
    a=item["assets"].get(k,{})
    epsg=a.get("proj:epsg",item["properties"].get("proj:epsg"))
    affine=a.get("proj:transform")
    shape=a.get("proj:shape")
    if not isinstance(epsg,int) or not affine or len(affine)<6 or not shape or len(shape)!=2:
        return False
    x,y=transform("EPSG:4326",f"EPSG:{epsg}",[row["longitude"]],[row["latitude"]])
    gx=Affine(*affine[:6])
    col,row_f=(~gx) @ (x[0],y[0])
    # Need the 64×64 / 640 m red footprint, and at least an additional
    # coarse source cell around the corresponding SCL resampling window.
    pad=32 if k=="red" else 18
    return pad<=col<shape[1]-pad and pad<=row_f<shape[0]-pad


def candidate_items(row,city,cache):
    t0=date.fromisoformat(row["t0"])
    month=(t0-timedelta(days=2)).replace(day=1)
    items=[]
    # Municipality (public coarse box) and whole calendar month only leave host.
    # Per-property footprint and exact pre-date filtering happen on the laptop.
    for _ in range(7):
        for item in get_month(row["market"],month,city,cache):
            props=item["properties"]
            b=item.get("bbox",[])
            if len(b)!=4 or not (b[0]<=row["longitude"]<=b[2] and b[1]<=row["latitude"]<=b[3]):
                continue
            if item.get("collection")!=COLLECTION or not all(a in item.get("assets",{}) for a in ASSETS):
                continue
            if (props.get("datetime") and eligible_scene(props["datetime"],row["t0"])
                and all(supports_native_chip(row,item,k) for k in ("red","scl"))):
                items.append(item)
        if len(items)>=2 or (month-timedelta(days=1)) < t0-timedelta(days=180):
            break
        month=(month-timedelta(days=1)).replace(day=1)
    return sorted(items,key=lambda i:(-utc_datetime(i["properties"]["datetime"]).timestamp(),i["id"]))


def qa_for(scl, valid):
    import numpy as np
    spatial=np.logical_and.reduce(valid) & (scl!=0)
    cloud=np.isin(scl,[8,9,10]); shadow=scl==3
    clear=spatial & ~np.isin(scl,[1,3,8,9,10,11])
    qa={"spatial_valid":float(spatial.mean()),"clear":float(clear.mean()),
        "cloud":float(cloud.mean()),"shadow":float(shadow.mean()),
        "cloud_denominator":"all 4096 chip pixels"}
    return clear,qa


def qa_pass(qa):
    return qa["spatial_valid"]>=MIN_VALID and qa["clear"]>=MIN_CLEAR


class ChipQAReject(ImageReject):
    """Private, coarse stage diagnostics without scene or location metadata."""

    def __init__(self, stage, qa):
        super().__init__("chip_fails_preregistered_qa")
        self.diagnostic = {
            "version": 1,
            "stage": stage,
            "below_spatial_valid": qa["spatial_valid"] < MIN_VALID,
            "below_clear": qa["clear"] < MIN_CLEAR,
        }


def require_chip_qa(qa, stage):
    if not qa_pass(qa):
        raise ChipQAReject(stage, qa)


def read_chip(row,item,proxy):
    import numpy as np
    import rasterio as rio
    from rasterio.warp import transform, reproject, Resampling
    from rasterio.windows import Window, bounds, from_bounds

    values,valid=[],[]
    meta={k:band_metadata(item,k) for k in ASSETS}
    provenance={k:{"href":u,**spec} for k,(u,spec) in meta.items()}
    env={"GDAL_DISABLE_READDIR_ON_OPEN":"EMPTY_DIR","CPL_VSIL_CURL_ALLOWED_EXTENSIONS":".tif",
         "GDAL_HTTP_MAX_RETRY":"0","GDAL_HTTP_TIMEOUT":"30","VSI_CACHE":"FALSE",
         "GDAL_HTTP_MULTIRANGE":"NO","CPL_CURL_VERBOSE":"NO"}

    def metric_10m(d):
        if (abs(d.res[0]-10)>.001 or abs(d.res[1]-10)>.001 or not d.crs
            or d.crs.is_geographic or str(d.crs.linear_units).lower() not in {"metre","meter"}):
            raise ImageReject("non_metric_or_unexpected_band_grid")

    def append_values(d,k,win):
        raw=d.read(1,window=win,masked=True)
        if raw.shape!=(SIZE,SIZE):
            raise ImageReject("unexpected_chip_dimensions")
        spec=meta[k][1]
        valid.append((~np.ma.getmaskarray(raw)) & (raw.data!=spec["nodata"]))
        values.append(raw.data.astype("float32")*spec["scale"]+spec["offset"])

    with rio.Env(**env):
        with rio.open(proxy.register(meta["red"][0])) as d:
            metric_10m(d)
            px,py=transform("EPSG:4326",d.crs,[row["longitude"]],[row["latitude"]])
            rr,cc=d.index(px[0],py[0])
            window=Window(cc-SIZE//2,rr-SIZE//2,SIZE,SIZE)
            if cc-SIZE//2<0 or rr-SIZE//2<0 or cc+SIZE//2>d.width or rr+SIZE//2>d.height:
                raise ImageReject("outside_native_full_footprint")
            reference=d.crs,d.transform
            chip_transform=d.window_transform(window)
            box=bounds(window,d.transform)
            append_values(d,"red",window)

        with rio.open(proxy.register(meta["scl"][0])) as d:
            if d.crs!=reference[0] or any(abs(v-20)>.001 for v in d.res):
                raise ImageReject("scl_unexpected_grid")
            ww=from_bounds(*box,d.transform)
            x,y=math.floor(ww.col_off),math.floor(ww.row_off)
            sw=Window(x,y,math.ceil(ww.col_off+ww.width)-x,math.ceil(ww.row_off+ww.height)-y)
            if x<0 or y<0 or x+sw.width>d.width or y+sw.height>d.height:
                raise ImageReject("scl_off_native_footprint")
            a=d.read(1,window=sw,masked=True).filled(0)
            scl=np.zeros((SIZE,SIZE),dtype=np.uint8)
            reproject(a,scl,src_transform=d.window_transform(sw),src_crs=d.crs,src_nodata=0,
                dst_transform=chip_transform,dst_crs=reference[0],dst_nodata=0,resampling=Resampling.nearest)

        # Red validity × SCL is an upper bound on the full-band clear
        # intersection. A failed upper bound cannot recover from extra bands.
        _,prescreen=qa_for(scl,valid)
        require_chip_qa(prescreen, "red_scl_upper_bound")
        for k in BANDS[1:]:
            with rio.open(proxy.register(meta[k][0])) as d:
                metric_10m(d)
                if (d.crs,d.transform)!=reference:
                    raise ImageReject("reflectance_bands_off_grid")
                append_values(d,k,window)

    clear,qa=qa_for(scl,valid)
    require_chip_qa(qa, "full_band_intersection")
    arr=np.stack(values)
    features=[float(v) for b in arr for v in (b[clear].mean(),b[clear].std(),*np.quantile(b[clear],[.25,.75]))]
    if not np.isfinite(features).all():
        raise ImageReject("nonfinite_spectral_features")
    return arr,clear,features,qa,provenance,box,reference[0].to_string()


def run(per_market, expanded=False, diagnostic_rows=None):
    import numpy as np
    import rasterio
    diagnostic=diagnostic_rows is not None
    prefix="qa-diagnostic-v1/" if diagnostic else "expanded-v1/" if expanded else ""
    rows=diagnostic_rows if diagnostic else read_private_json(prefix+"sales.json")
    cfg=read_config()
    validate_rows(rows,cfg)
    if diagnostic and (expanded or per_market!=16 or not 1<=len(rows)<=48
                       or any(n>16 for n in Counter(r["market"] for r in rows).values())):
        raise ValueError("invalid QA diagnostic cohort")
    if (expanded and per_market != 32) or (not expanded and not 1<=per_market<=24):
        raise ValueError("must respect the development chip cap")
    folder=PRIVATE/prefix/"chips"
    folder.mkdir(parents=True,exist_ok=True)
    manifest={"collection":COLLECTION,"date_semantics":"retrospective acquisition only",
              "scl_rule":{"min_valid":MIN_VALID,"min_clear":MIN_CLEAR},"footprint_policy":"catalog_native_red_scl_v1",
              "attempts":{}}
    checkpoint=PRIVATE/prefix/"chip-manifest.json"
    if diagnostic:
        # Reserve this single invocation before the first catalog lookup.
        # Exclusive create disallows concurrent writers or a silent rerun.
        marker=PRIVATE/prefix/"started"
        with marker.open("x") as handle:
            handle.write("geoshift.qa-imagery/v1\n")
        if checkpoint.exists():
            raise ValueError("diagnostic checkpoint already exists")
        write_private_json(checkpoint,manifest)
    if checkpoint.exists() and not diagnostic:
        prior=read_private_json(prefix+"chip-manifest.json")
        if any(prior[k]!=manifest[k] for k in ("collection","date_semantics","scl_rule","footprint_policy")):
            raise ValueError("existing chip manifest has incompatible collection or QA")
        manifest=prior
    elif expanded:
        from shutil import copyfile
        from .benchmark import verify_image_export
        old_rows=read_private_json("sales.json")
        old_export=read_private_json("sales-with-images.json")
        old_manifest=read_private_json("chip-manifest.json")
        verify_image_export(old_export,old_rows,old_manifest)
        old={key_for(r):r for r in old_rows}
        new={key_for(r):r for r in rows}
        audit=read_private_json("expanded-v1/audit-progress.json")
        if (audit["status"]!="audit_complete_not_scored"
            or Counter(r["market"] for r in rows)!={"Bordeaux":32,"Nantes":32,"Toulouse":32}
            or len(old)!=48 or old.keys()!=old_manifest["attempts"].keys()
            or any(new.get(k)!=r for k,r in old.items())):
            raise ValueError("expanded development cohort failed reuse contract")
        manifest["attempts"]=old_manifest["attempts"].copy()
        for k, attempt in manifest["attempts"].items():
            if attempt["status"]=="accepted":
                copyfile(PRIVATE/"chips"/(k+".npz"),folder/(k+".npz"))
        write_private_json(checkpoint,manifest)
    cache={}
    picked=Counter()
    status=Counter()
    by_market=[[r for r in rows if r["market"]==m] for m in sorted(cfg["markets"])]
    work_order=rows if diagnostic else [group[i] for i in range(max(map(len,by_market),default=0))
                for group in by_market if i<len(group)]
    resumable_failures={"catalog_asset_or_schema_failed","catalog_http_failed"}
    with ScanProxy(MAX_TOTAL_ASSET) as proxy:
        for row in work_order:
            if proxy.fatal_status is not None:
                raise ImageReject(f"provider_access_stopped_http_{proxy.fatal_status}")
            m=row["market"]
            k=key_for(row)
            if picked[m]>=per_market:
                row["image_status"]="not_in_bounded_image_sample"
                continue
            picked[m]+=1
            record=manifest["attempts"].get(k)
            if record and record["status"] not in resumable_failures:
                if record["status"]=="accepted":
                    chip=folder/(k+".npz")
                    if not chip.is_file() or hashlib.sha256(chip.read_bytes()).hexdigest()!=record["chip_sha256"]:
                        raise ValueError("existing chip data changed")
                outcome=record
            else:
                attempt_start=time.monotonic()
                bytes_before=proxy.bytes
                outcome={"status":"no_eligible_scene"}
                picked_scene_date=None
                try:
                    items=candidate_items(row,cfg["markets"][m],cache)
                    if items:
                        # The first geometry/metadata eligible item is frozen;
                        # no searching for a better image after failed quality.
                        item=items[0]
                        if diagnostic:
                            picked_scene_date=utc_datetime(item["properties"]["datetime"]).date().isoformat()
                        arr,mask,feat,qa,prov,box,crs=read_chip(row,item,proxy)
                        chip=folder/(k+".npz")
                        np.savez_compressed(chip,reflectance=arr,clear=mask)
                        outcome={"status":"accepted","scene_id":item["id"],
                            "scene_acquired":item["properties"]["datetime"],
                            "catalog_created":item["properties"].get("created"),
                            "effective_t0":row["t0"],"assets":prov,"qa":qa,"box":box,"crs":crs,
                            "features":feat,"chip_sha256":hashlib.sha256(chip.read_bytes()).hexdigest()}
                except ChipQAReject as exc:
                    outcome={"status":str(exc),"qa_diagnostic":exc.diagnostic}
                except ImageReject as exc:
                    outcome={"status":str(exc)}
                except HTTPError as exc:
                    if exc.code in (403,429):
                        raise ImageReject(f"provider_access_stopped_http_{exc.code}") from None
                    outcome={"status":"catalog_http_failed"}
                except (OSError,rasterio.errors.RasterioError,KeyError,ValueError):
                    outcome={"status":"catalog_asset_or_schema_failed"}
                if diagnostic and picked_scene_date is not None:
                    outcome["scene_date_utc"]=picked_scene_date
                outcome["remote_range_bytes_reserved"]=proxy.bytes-bytes_before
                outcome["attempt_seconds"]=round(time.monotonic()-attempt_start,2)
                manifest["attempts"][k]=outcome
                write_private_json(checkpoint,manifest)
            row["image_status"]=outcome["status"]
            if outcome["status"]=="accepted":
                row.update({"chip_key":k,"chip_sha256":outcome["chip_sha256"],"image_features":outcome["features"],
                    "scene_id":outcome["scene_id"],"scene_acquired":outcome["scene_acquired"],
                    "image_qa_accepted":True})
            status[(m,outcome["status"])]+=1
            if sum(picked.values())%6==0:
                print("Processed",sum(picked.values()),"bounded queries/chips; reserved asset bytes",proxy.bytes,flush=True)
        manifest["bounded_reserved_asset_bytes_last_run"]=proxy.bytes
        manifest["asset_byte_budget"]=MAX_TOTAL_ASSET
        manifest["catalog_response_bytes_last_run"]=cache.get("_reserved",0)
    validate_rows(rows,cfg)
    write_private_json(checkpoint,manifest)
    write_private_json(PRIVATE/prefix/"sales-with-images.json",rows)
    summary={m:{state:n for (m0,state),n in status.items() if m0==m} for m in picked}
    print("Real Sentinel-2 chips, safe aggregate:",summary,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--per-market",type=int,default=4)
    p.add_argument("--expanded-v1",action="store_true")
    args=p.parse_args()
    run(args.per_market,args.expanded_v1)
