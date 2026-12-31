"""One-shot, development-only stage diagnostics, never efficacy scoring."""
from collections import Counter
from datetime import date
import hashlib
import json

from .imagery import key_for, run
from .pilot import PRIVATE, read_private_json, write_private_json
from .qa_roster import NEXT, prepare


def summarize(roster, audited, outcomes):
    planned = Counter()
    for row in roster:
        day = date.fromisoformat(row["sale_day"])
        stratum = (row["market"],(day.month-1)//3+1)
        planned[stratum,"planned"] += 1
        state = audited.get(row["sale_id"])
        if state != "accepted":
            planned[stratum,"metadata_"+str(state)] += 1
            continue
        entry = outcomes.get(key_for(row))
        planned[stratum,"attempted" if entry else "censored_before_checkpoint"] += 1
    stages = Counter()
    dates = Counter()
    for outcome in outcomes.values():
        status = outcome["status"]
        stages[status] += 1
        if outcome.get("scene_date_utc"):
            dates[outcome["scene_date_utc"]] += 1
        if status == "chip_fails_preregistered_qa":
            diag = outcome.get("qa_diagnostic")
            if (not diag or diag.get("version")!=1
                    or diag.get("stage") not in ("red_scl_upper_bound","full_band_intersection")):
                raise ValueError("new QA rejection has no valid diagnostics")
            stages["stage:"+diag["stage"]] += 1
            for flag in ("below_spatial_valid","below_clear"):
                if type(diag.get(flag)) is not bool:
                    raise ValueError("new QA rejection is missing a threshold flag")
                if diag[flag]:
                    stages[diag["stage"]+":"+flag] += 1
            if diag["below_spatial_valid"] and diag["below_clear"]:
                stages[diag["stage"]+":both"] += 1
    return {"coverage":{"|".join(map(str,(*stratum,state))):n for (stratum,state),n in planned.items()},
            "outcomes":dict(stages), "scene_date_clusters":len(dates),
            "largest_scene_date_cluster":max(dates.values(),default=0)}


def accepted_subset(roster, rows, receipt):
    digest=hashlib.sha256(json.dumps(roster,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    decisions=receipt["decisions"]
    requested={r["sale_id"] for r in roster["candidate_keys"]}
    if (receipt.get("schema")!="geoshift.qa-audit/v1" or receipt.get("roster_sha256")!=digest
        or receipt.get("source_stop") or requested!=decisions.keys()
        or {r["sale_id"] for r in rows}!=requested or len(rows)!=len(requested)
        or len(decisions)!=receipt.get("requests")
        or any(v not in ("accepted","quarantined") for v in decisions.values())):
        raise ValueError("diagnostic requires a complete, exact, successfully audited roster")
    return [r for r in rows if decisions[r["sale_id"]]=="accepted"]


def main():
    roster,rows=prepare(include_rows=True)
    if read_private_json(NEXT+"roster.json")!=roster:
        raise ValueError("private roster differs from the audited contract")
    audit=read_private_json(NEXT+"audit.json")
    accepted=accepted_subset(roster,rows,audit)
    # This dispatch is only allowed after exact provenance, disjointness,
    # frozen roster and full metadata closeout have been verified.
    try:
        run(16,diagnostic_rows=accepted)
    finally:
        if (PRIVATE/NEXT/"chip-manifest.json").exists():
            manifest=read_private_json(NEXT+"chip-manifest.json")
            result=summarize(roster["candidate_keys"],audit["decisions"],manifest["attempts"])
            write_private_json(PRIVATE/NEXT/"summary.json",result)
            print("QA diagnostic aggregates:",result,flush=True)


if __name__=="__main__":
    main()
