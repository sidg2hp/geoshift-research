"""Separate, resumable expansion of the verified development cohort."""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
import gzip
import hashlib
import time
from urllib.error import HTTPError, URLError

from .acquire_dvf import RESOURCE, audit_mutation
from .pilot import PRIVATE, extract_sales, read_config, read_private_json, validate_rows, write_private_json

EXPANDED=PRIVATE/"expanded-v1"
AUDIT_CAP=32
MAX_REQUESTS_PER_RUN=24
MAX_CUMULATIVE_ATTEMPTS=128
MAX_SECONDS_BEFORE_STARTING_NEXT_REQUEST=360


def identity(r):
    return hashlib.sha256(("geomutation-private-audit-v1:"+r["sale_id"]).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def run(limit):
    if not 1<=limit<=MAX_REQUESTS_PER_RUN:
        raise ValueError("request count outside preregistered stage cap")
    cfg=read_config()
    source=read_private_json("source-manifest.json")
    prior=read_private_json("sales.json")
    validate_rows(prior,cfg)
    if source["resource_id"]!=RESOURCE:
        raise ValueError("source vintage changed")
    prospective,sources={},{}
    for m,c in cfg["markets"].items():
        p=PRIVATE/"raw"/f'dvf-2024-development-{c["commune"]}.csv.gz'
        if not p.is_file():
            raise RuntimeError("need already acquired exact development source snapshots")
        blob=gzip.decompress(p.read_bytes())
        digest=hashlib.sha256(blob).hexdigest()
        if m in source["sources"] and digest!=source["sources"][m]["raw_csv_sha256"]:
            raise ValueError("source snapshot changed since first pilot")
        rows,counts=extract_sales(p,m,c,2024,7,AUDIT_CAP)
        if len(rows)!=AUDIT_CAP:
            raise ValueError("not enough deterministic candidates for expanded run")
        prospective.update({identity(r):(m,c,r) for r in rows})
        sources[m]={"raw_csv_sha256":digest,"raw_csv_bytes":len(blob),"stage_audit":counts}
    immutable={"resource_id":RESOURCE,"sample_cap_per_commune":AUDIT_CAP,
               "sources":sources,"candidate_ids":sorted(prospective),"role":"development_only"}
    cp=EXPANDED/"audit-progress.json"
    if cp.exists():
        progress=read_private_json("expanded-v1/audit-progress.json")
        if progress["contract"]!=immutable:
            raise ValueError("candidate/source differs from expanded checkpoint")
    else:
        progress={"contract":immutable,"status":"incomplete","adjudicated":{},"network_requests":0,
                  "unresolved_requests":0,"previous_private_attestations":0,"created_utc":now()}
        expected_previous={"Nantes":24,"Toulouse":24}
        count=Counter(r["market"] for r in prior)
        if dict(count)!=expected_previous:
            raise ValueError("previous audit is not the verified first pilot")
        for r in prior:
            k=identity(r)
            if k not in prospective or prospective[k][2]!=r:
                raise ValueError("old verified row differs from deterministic snapshot sample")
            progress["adjudicated"][k]={"status":"accepted","basis":"prior_verified_development_snapshot"}
            progress["previous_private_attestations"]+=1
        write_private_json(cp,progress)
    choices=[(key,v) for key,v in prospective.items() if key not in progress["adjudicated"]]
    # Round robin schedules one candidate per development commune before the next.
    pending={m:[(k,v) for k,v in choices if v[0]==m] for m in cfg["markets"]}
    ordered=[g[i] for i in range(max((len(g) for g in pending.values()),default=0))
             for g in pending.values() if i<len(g)]
    t0=time.monotonic()
    stop="request_cap_or_deadline"
    for k,(market,c,row) in ordered[:limit]:
        if (time.monotonic()-t0>MAX_SECONDS_BEFORE_STARTING_NEXT_REQUEST
            or progress["network_requests"]>=MAX_CUMULATIVE_ATTEMPTS):
            break
        time.sleep(.4)
        progress["network_requests"]+=1
        progress["last_attempt_utc"]=now()
        # Save before opening network; interrupted attempts are accounted for.
        write_private_json(cp,progress)
        try:
            ok=audit_mutation(row,c)
        except (TimeoutError,URLError,ValueError) as e:
            progress["unresolved_requests"]+=1
            progress["network_stop"]={"kind":type(e).__name__,"http_status":getattr(e,"code",None)}
            write_private_json(cp,progress)
            stop="source_transient_or_integrity_failure_resume_without_replacing"
            break
        progress["adjudicated"][k]={"status":"accepted" if ok else "quarantined",
                                     "basis":"exact_whole_resource_address_price_free_audit","utc":now()}
        write_private_json(cp,progress)
    if len(progress["adjudicated"])==len(prospective):
        accepted=[r for k,(_,_,r) in prospective.items() if progress["adjudicated"][k]["status"]=="accepted"]
        validate_rows(accepted,cfg)
        write_private_json(EXPANDED/"sales.json",accepted)
        progress["status"]="audit_complete_not_scored"
        progress["completed_utc"]=now()
        stop="expanded_audit_complete"
    progress["stop_reason"]=stop
    write_private_json(cp,progress)
    sums=Counter((prospective[k][0],x["status"]) for k,x in progress["adjudicated"].items())
    print("Expanded development only; retained/quarantined:",dict(sums),"; total requests",progress["network_requests"],";",stop,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--requests",type=int,default=16)
    run(p.parse_args().requests)
