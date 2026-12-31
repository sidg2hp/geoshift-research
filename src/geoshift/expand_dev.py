"""Separate, resumable expansion of the verified development cohort."""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import re
import time
from urllib.error import HTTPError, URLError

from .acquire_dvf import RESOURCE, SOURCE, SOURCE_SCHEMA, audit_mutation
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


AUDIT_SCHEMA = "geoshift.dvf-audit/v1"
LEGACY_PRIOR = {"Nantes":24,"Toulouse":24}


def source_receipts(source, markets):
    if source.get("resource_id") != RESOURCE or source.get("source") != SOURCE:
        raise ValueError("source identity changed")
    schema, status = source.get("schema"), source.get("status")
    recovered = (schema is None and status == "development_only_partial_recovery")
    if not recovered and (schema not in (None, SOURCE_SCHEMA)
                          or status != "development_engineering_only"
                          or source.get("source_year") != 2024):
        raise ValueError("unsupported DVF source manifest")
    entries = source["sources"]
    if set(entries) != (set(LEGACY_PRIOR) if recovered else set(markets)):
        raise ValueError("source receipt coverage mismatch")
    receipts = {}
    for m, entry in entries.items():
        if recovered and entry.get("source_year") != 2024:
            raise ValueError("invalid legacy recovery vintage")
        digest = entry.get("raw_csv_sha256" if recovered else "sha256")
        size = entry.get("raw_csv_bytes" if recovered else "downloaded_bytes")
        if (not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest)
                or type(size) is not int or size <= 0):
            raise ValueError("invalid DVF source receipt")
        receipts[m] = (digest, size)
    return recovered, receipts


def validate_checkpoint(progress, contract, prior_keys):
    if progress.get("schema") not in (None, AUDIT_SCHEMA) or progress.get("contract") != contract:
        raise ValueError("candidate/source differs from expanded checkpoint")
    adjudicated = progress["adjudicated"]
    candidates = set(contract["candidate_ids"])
    if not prior_keys <= adjudicated.keys() <= candidates:
        raise ValueError("audit decisions do not belong to the frozen cohort")
    if progress["previous_private_attestations"] != len(prior_keys):
        raise ValueError("audit checkpoint prior coverage changed")
    network = progress["network_requests"]
    unresolved = progress["unresolved_requests"]
    if (type(network) is not int or type(unresolved) is not int
        or not 0 <= unresolved <= network <= MAX_CUMULATIVE_ATTEMPTS
        or len(adjudicated)-len(prior_keys)+unresolved > network):
        raise ValueError("audit checkpoint counters inconsistent")
    for key, decision in adjudicated.items():
        expected = ("prior_verified_development_snapshot" if key in prior_keys else
                    "exact_whole_resource_address_price_free_audit")
        if (decision.get("basis") != expected or decision.get("status") not in ("accepted","quarantined")
            or (key in prior_keys and decision["status"] != "accepted")):
            raise ValueError("audit checkpoint has invalid decision")
    if (progress["status"] not in ("incomplete", "audit_complete_not_scored")
        or (progress["status"] == "audit_complete_not_scored" and adjudicated.keys() != candidates)):
        raise ValueError("audit completion state inconsistent")


def run(limit):
    if not 1<=limit<=MAX_REQUESTS_PER_RUN:
        raise ValueError("request count outside preregistered stage cap")
    cfg=read_config()
    source=read_private_json("source-manifest.json")
    prior=read_private_json("sales.json")
    validate_rows(prior,cfg)
    recovered, receipts=source_receipts(source,cfg["markets"])
    prospective,sources={},{}
    for m,c in cfg["markets"].items():
        p=PRIVATE/"raw"/f'dvf-2024-development-{c["commune"]}.csv.gz'
        if not p.is_file():
            raise RuntimeError("need already acquired exact development source snapshots")
        blob=gzip.decompress(p.read_bytes())
        digest=hashlib.sha256(blob).hexdigest()
        if m in receipts and (digest,len(blob))!=receipts[m]:
            raise ValueError("source snapshot changed since first pilot")
        rows,counts=extract_sales(p,m,c,2024,cfg["lead_days"],AUDIT_CAP)
        if len(rows)!=AUDIT_CAP:
            raise ValueError("not enough deterministic candidates for expanded run")
        prospective.update({identity(r):(m,c,r) for r in rows})
        sources[m]={"raw_csv_sha256":digest,"raw_csv_bytes":len(blob),"stage_audit":counts}
    immutable={"resource_id":RESOURCE,"sample_cap_per_commune":AUDIT_CAP,
               "sources":sources,"candidate_ids":sorted(prospective),"role":"development_only"}
    prior_keys={identity(r) for r in prior}
    if len(prior_keys)!=len(prior) or any(prospective.get(identity(r),(None,None,None))[2]!=r for r in prior):
        raise ValueError("old verified row differs from deterministic snapshot sample")
    count=Counter(r["market"] for r in prior)
    if recovered and count!=LEGACY_PRIOR:
        raise ValueError("legacy recovery is not the verified two-city pilot")
    if not recovered:
        if any(count[m]!=source["markets"][m]["mutation_audit"]["retained"] for m in receipts):
            raise ValueError("clean source receipt and verified sales disagree")
    cp=EXPANDED/"audit-progress.json"
    if cp.exists():
        progress=read_private_json("expanded-v1/audit-progress.json")
        validate_checkpoint(progress,immutable,prior_keys)
        if progress["status"]=="audit_complete_not_scored":
            accepted=[r for k,(_,_,r) in prospective.items() if progress["adjudicated"][k]["status"]=="accepted"]
            # A historical recovery may order accepted records differently, but
            # must not omit, duplicate or change any original record.
            saved=read_private_json("expanded-v1/sales.json")
            if len(saved)!=len(accepted) or {identity(r):r for r in saved}!={identity(r):r for r in accepted}:
                raise ValueError("completed audit export differs from checkpoint")
            print("Verified existing expanded development audit; no network requests",flush=True)
            return
        progress["schema"]=AUDIT_SCHEMA
    else:
        progress={"schema":AUDIT_SCHEMA,"contract":immutable,"status":"incomplete",
                  "adjudicated":{},"network_requests":0,"unresolved_requests":0,
                  "previous_private_attestations":len(prior_keys),"created_utc":now()}
        for k in prior_keys:
            progress["adjudicated"][k]={"status":"accepted","basis":"prior_verified_development_snapshot"}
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
