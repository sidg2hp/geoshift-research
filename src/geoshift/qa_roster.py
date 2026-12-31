"""Prepare a private, unaudited, no-overlap QA diagnostic roster. No requests."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import gzip
import hashlib

from .benchmark import verify_image_export
from .pilot import PRIVATE, extract_sales, read_config, read_private_json, validate_rows, write_private_json

BASE = "expanded-v1/"
NEXT = "qa-diagnostic-v1/"
CITIES = ("Bordeaux", "Nantes", "Toulouse")
PER_STRATUM = 4


def rank(row):
    return hashlib.sha256(("geoshift-qa-roster-v1:"+row["sale_id"]).encode()).hexdigest()


def select(candidates, attempted, cities=CITIES, *, ranking=rank):
    if any(not r.get("sale_id") or not r.get("parcel_id") for r in (*attempted, *candidates)):
        raise ValueError("exact parcel and sale identities are required")
    seen_sale = {r["sale_id"] for r in attempted}
    seen_parcel = {r["parcel_id"] for r in attempted}
    strata = defaultdict(list)
    for row in sorted(candidates,key=ranking):
        day = date.fromisoformat(row["sale_day"])
        if row["market"] not in cities or row["role"] != "development" or day.year != 2024:
            raise ValueError("new roster must use pinned 2024 development communes")
        stratum = (row["market"], (day.month-1)//3+1)
        if (row["sale_id"] in seen_sale or row["parcel_id"] in seen_parcel
                or len(strata[stratum])>=PER_STRATUM):
            continue
        strata[stratum].append(row)
        seen_sale.add(row["sale_id"])
        seen_parcel.add(row["parcel_id"])
    order = [(m,q) for q in range(1,5) for m in cities]
    return [strata[k][i] for i in range(PER_STRATUM) for k in order if i<len(strata[k])]


def frozen_candidates():
    cfg = read_config()
    if tuple(sorted(cfg["markets"])) != CITIES or cfg["source_year"] != 2024:
        raise ValueError("unrecognized development source scope")
    old = read_private_json(BASE+"sales.json")
    export = read_private_json(BASE+"sales-with-images.json")
    manifest = read_private_json(BASE+"chip-manifest.json")
    verify_image_export(export,old,manifest,PRIVATE/BASE/"chips",require_complete=True)
    audit = read_private_json(BASE+"audit-progress.json")
    if audit["status"] != "audit_complete_not_scored":
        raise ValueError("prior audit is incomplete")
    candidates = []
    digests = {}
    for market in CITIES:
        city = cfg["markets"][market]
        path = PRIVATE/"raw"/f'dvf-2024-development-{city["commune"]}.csv.gz'
        blob = gzip.decompress(path.read_bytes())
        pinned = audit["contract"]["sources"][market]
        digest = hashlib.sha256(blob).hexdigest()
        if digest != pinned["raw_csv_sha256"] or len(blob) != pinned["raw_csv_bytes"]:
            raise ValueError("raw cohort snapshot changed")
        # Extract every eligible candidate from the frozen local snapshot.
        # Existing extraction cannot produce more rows than the source has bytes.
        rows, _ = extract_sales(path,market,city,2024,cfg["lead_days"],len(blob))
        candidates.extend(rows)
        digests[market] = digest
    return cfg, old, candidates, digests


def prepare(save=False, include_rows=False):
    cfg, old, candidates, digests = frozen_candidates()
    rows = select(candidates,old)
    validate_rows(rows,cfg)
    counts = Counter((r["market"], (date.fromisoformat(r["sale_day"]).month-1)//3+1) for r in rows)
    plan = {"schema":"geoshift.qa-roster/v1","status":"proposed_not_mutation_audited",
            "raw_source_sha256":digests,"prior_sale_count":len(old),
            "planned":{m:{str(q):counts[m,q] for q in range(1,5)} for m in CITIES},
            "candidate_keys":[{k:r[k] for k in ("market","sale_day","sale_id","parcel_id")} for r in rows]}
    path = PRIVATE/NEXT/"roster.json"
    if save:
        if path.exists():
            if read_private_json(NEXT+"roster.json") != plan:
                raise ValueError("existing private roster differs; refusing to replace")
        else:
            write_private_json(path,plan)
    print("Private unaudited roster aggregate only:",plan["planned"],"; novel sales:",len(rows),flush=True)
    return (plan,rows) if include_rows else plan


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true")
    prepare(parser.parse_args().save)
