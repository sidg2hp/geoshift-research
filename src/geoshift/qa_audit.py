"""Metadata-only whole-mutation audit, limited to the frozen diagnostic roster."""
import hashlib
import json
import time
from urllib.error import URLError

from .acquire_dvf import audit_mutation
from .pilot import PRIVATE, read_config, read_private_json, write_private_json
from .qa_roster import NEXT, prepare

CAP = 48
DEADLINE = 850


def audit_candidates(rows, cities, receipt, save, verify=audit_mutation):
    if len(rows)>CAP or len({r["sale_id"] for r in rows})!=len(rows):
        raise ValueError("diagnostic roster outside fixed audit bounds")
    known={r["sale_id"] for r in rows}
    decisions=receipt["decisions"]
    if (not decisions.keys() <= known or not 0 <= len(decisions)<=receipt["requests"]<=CAP
        or any(s not in ("accepted","quarantined","unresolved") for s in decisions.values())):
        raise ValueError("diagnostic audit receipt is inconsistent")
    t0=time.monotonic()
    for r in rows:
        k=r["sale_id"]
        if k in decisions:
            continue
        if receipt["requests"]>=CAP or time.monotonic()-t0>DEADLINE:
            break
        # Mark unresolved before opening the source: never auto-retry a transient
        # or interrupted request, and do not fill its slot with another sale.
        decisions[k]="unresolved"
        receipt["requests"]+=1
        save(receipt)
        try:
            ok=verify(r,cities[r["market"]])
        except (TimeoutError,URLError,ValueError,RuntimeError):
            receipt["source_stop"]=True
            save(receipt)
            break
        decisions[k]="accepted" if ok else "quarantined"
        save(receipt)
        time.sleep(.4)
    return receipt


def run():
    roster=prepare(save=False)
    if read_private_json(NEXT+"roster.json")!=roster:
        raise ValueError("saved diagnostic roster does not match frozen offline selection")
    digest=hashlib.sha256(json.dumps(roster,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    path=PRIVATE/NEXT/"audit.json"
    receipt=(read_private_json(NEXT+"audit.json") if path.exists() else
             {"schema":"geoshift.qa-audit/v1","roster_sha256":digest,"decisions":{},"requests":0})
    if receipt.get("schema")!="geoshift.qa-audit/v1" or receipt.get("roster_sha256")!=digest:
        raise ValueError("diagnostic audit refers to a different roster")
    if receipt.get("source_stop") or "unresolved" in receipt["decisions"].values():
        raise ValueError("diagnostic audit stopped; review unresolved requests before any continuation")
    audit_candidates(roster["candidate_keys"],read_config()["markets"],receipt,
                     lambda value:write_private_json(path,value))
    print("Private metadata audit aggregate:",
          {s:list(receipt["decisions"].values()).count(s) for s in ("accepted","quarantined","unresolved")},
          "; pending",len(roster["candidate_keys"])-len(receipt["decisions"]),flush=True)


if __name__=="__main__":
    run()
