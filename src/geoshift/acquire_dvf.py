"""Acquire only approved 2024 development communes, without address columns."""
from __future__ import annotations
import argparse
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from .pilot import PRIVATE, REQUIRED, extract_sales, read_config, validate_rows, write_private_json

RESOURCE = "e7421d40-c719-459c-a942-38d3a0a23fdf"
ORIGIN = "tabular-api.data.gouv.fr"
CSV_ENDPOINT = f"https://{ORIGIN}/api/resources/{RESOURCE}/data/csv/"
SOURCE = "https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees"
COLUMNS = sorted(REQUIRED)
AUDIT_COLUMNS = ("id_mutation", "code_commune", "numero_disposition", "id_parcelle", "type_local")
MAX_CSV_BYTES = 16 * 1024 * 1024
MAX_REQUESTS = 84
PAUSE_SEC = .33
SOURCE_SCHEMA = "geoshift.dvf-source/v1"


def fetch(params, max_bytes):
    q = urlencode(params, safe=",")
    req = Request(CSV_ENDPOINT+"?"+q, headers={"User-Agent": "GeoShift-development-pilot/0.2"})
    with urlopen(req, timeout=32) as r:
        if urlsplit(r.geturl()).hostname != ORIGIN:
            raise RuntimeError("official API unexpectedly redirected to another host")
        declared = r.headers.get("Content-Length")
        if declared is not None and int(declared) > max_bytes:
            raise RuntimeError("official response declared over byte limit")
        body=r.read(max_bytes+1)
        headers={k.lower():r.headers[k] for k in ("Last-Modified","ETag","Content-Type") if k in r.headers}
    if len(body) > max_bytes:
        raise RuntimeError("official response exceeded byte limit")
    headers.update({"coverage_url": CSV_ENDPOINT+"?"+q, "downloaded_bytes": len(body),
                    "sha256": hashlib.sha256(body).hexdigest(),
                    "fetched_utc": datetime.now(timezone.utc).isoformat()})
    return body,headers


def csv_rows(body, columns):
    f = io.StringIO(body.decode("utf-8-sig"))
    probe = f.read(4096)
    f.seek(0)
    dialect = csv.Sniffer().sniff(probe, delimiters=",;\t")
    reader = csv.DictReader(f,dialect=dialect)
    fields = reader.fieldnames or []
    if set(fields) != set(columns) or len(fields) != len(columns):
        raise ValueError("official export failed exact column allowlist")
    return reader


def stage_commune(target, city):
    body, receipt=fetch({"code_commune__exact":city["commune"],"columns":",".join(COLUMNS)},MAX_CSV_BYTES)
    rows=csv_rows(body,COLUMNS)
    count=0
    for row in rows:
        if row.get("code_commune") != city["commune"] or None in row:
            raise ValueError("official export returned off-cohort or malformed row")
        count += 1
    if count == 0:
        raise ValueError("official export returned no in-cohort records")
    # Preserve exact accepted resource response in deterministic gzip on the private device only.
    temporary=target.with_suffix(target.suffix+".tmp")
    temporary.write_bytes(gzip.compress(body,mtime=0))
    temporary.replace(target)
    receipt["rows_checked"] = count
    return receipt


def audit_mutation(row, city):
    mutation = row["sale_id"].split(":",1)[1]
    body,_=fetch({"id_mutation__exact":mutation,"columns":",".join(AUDIT_COLUMNS)},128*1024)
    members=list(csv_rows(body,AUDIT_COLUMNS))
    if any(r["id_mutation"] != mutation for r in members):
        raise ValueError("mutation audit returned an unrelated ID")
    return (len(members)==1 and members[0]["code_commune"]==city["commune"]
            and members[0]["id_parcelle"]==row["parcel_id"] and members[0]["type_local"]=="Maison"
            and bool(members[0]["numero_disposition"]))


def run(cap):
    cfg=read_config()
    if cfg["source_year"] != 2024 or not 1 <= cap <= 26 or len(cfg["markets"])*(cap+1)>MAX_REQUESTS:
        raise ValueError("audit request cap exceeded or wrong official vintage")
    if (PRIVATE / "source-manifest.json").exists():
        raise ValueError("private source snapshot already exists; do not silently replace it")
    pd=PRIVATE/"raw"
    pd.mkdir(parents=True,exist_ok=True)
    sources,audits,accepted={}, {}, []
    for market,city in cfg["markets"].items():
        local=pd/f'dvf-2024-development-{city["commune"]}.csv.gz'
        if local.exists():
            raise ValueError("existing private source artifact requires intentional review")
        sources[market]=stage_commune(local,city)
        rows,counts=extract_sales(local,market,city,2024,cfg["lead_days"],cap)
        outcomes={"retained":0,"quarantined":0}
        for row in rows:
            time.sleep(PAUSE_SEC)
            if audit_mutation(row,city):
                accepted.append(row)
                outcomes["retained"] += 1
            else:
                outcomes["quarantined"] += 1
        audits[market]={"commune_export":counts,"mutation_audit":outcomes}
        print(f"{market}: exported {sources[market]['rows_checked']} source rows; audited and retained {outcomes['retained']} development sales.",flush=True)
    validate_rows(accepted,cfg)
    write_private_json(PRIVATE/"sales.json",accepted)
    write_private_json(PRIVATE/"source-manifest.json",{
        "schema":SOURCE_SCHEMA,
        "status":"development_engineering_only",
        "source":SOURCE,"resource_id":RESOURCE,"source_year":2024,
        "cutoff":"7 days before realized sale; closed transactions retrospectively aligned.",
        "point_in_time":"DVF structural features are retrospective proxy measurements, not verified present at t0; no comparables.",
        "license_release":"Keep the source, identifiers, chips and row-level outputs on this device; do not redistribute or index.",
        "bounds":{"per_commune_export_bytes":MAX_CSV_BYTES,"mutation_queries_per_commune":cap,"individual_audit_has_no_prices":True},
        "sources":sources,"markets":audits,
    })
    print("Validated development cohort; all fine-grained files kept outside Git.",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--audit-per-commune",type=int,default=24)
    run(p.parse_args().audit_per_commune)
