"""Freeze and audit a fresh development cohort for the paired coverage experiment."""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json

from .benchmark import verify_image_export
from .imagery import key_for
from .pilot import PRIVATE, read_private_json, validate_rows, write_private_json
from .qa_audit import audit_candidates
from .qa_diagnostic import accepted_subset
from .qa_roster import BASE, CITIES, NEXT, frozen_candidates, select

PREFIX = "composite-v1/"


def signature(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def prepare():
    cfg, prior, candidates, sources = frozen_candidates()
    pilot = read_private_json("sales.json")
    expanded = {r["sale_id"]: r for r in prior}
    if len(pilot) != 48 or len(prior) != 96 or any(expanded.get(r["sale_id"]) != r for r in pilot):
        raise ValueError("the expanded cohort must contain the exact original pilot")

    diagnostic = read_private_json(NEXT + "roster.json")
    diagnostic_keys = diagnostic["candidate_keys"]
    by_sale = {r["sale_id"]: r for r in candidates}
    diagnostic_rows = [by_sale[r["sale_id"]] for r in diagnostic_keys]
    if (len(diagnostic_rows) != 48 or diagnostic["raw_source_sha256"] != sources
            or any(any(row[k] != value for k, value in key.items())
                   for row, key in zip(diagnostic_rows, diagnostic_keys))):
        raise ValueError("earlier disjoint QA roster changed")
    validate_rows(prior + diagnostic_rows, cfg)
    approved = accepted_subset(diagnostic, diagnostic_rows, read_private_json(NEXT + "audit.json"))
    old_manifest = read_private_json(NEXT + "chip-manifest.json")
    if set(old_manifest["attempts"]) != {key_for(row) for row in approved}:
        raise ValueError("earlier QA diagnostic has incomplete imagery decisions")
    verify_image_export(read_private_json(NEXT + "sales-with-images.json"), approved, old_manifest,
                        PRIVATE / NEXT / "chips")

    exclusions = prior + diagnostic_rows
    rows = select(candidates, exclusions, ranking=lambda row:
                  hashlib.sha256(("geoshift-composite-roster-v1:" + row["sale_id"]).encode()).hexdigest())
    validate_rows(exclusions + rows, cfg)
    counts = Counter((r["market"], (date.fromisoformat(r["sale_day"]).month - 1) // 3 + 1)
                     for r in rows)
    plan = {"schema": "geoshift.composite-roster/v1",
            "raw_source_sha256": sources,
            "excluded_cohort_sizes": {BASE.strip("/"): len(prior), NEXT.strip("/"): len(diagnostic_rows)},
            "exclusion_sha256": signature(sorted((r["sale_id"], r["parcel_id"]) for r in exclusions)),
            "planned": {m: {str(q): counts[m, q] for q in range(1, 5)} for m in CITIES},
            "candidate_keys": [{k: r[k] for k in ("market", "sale_day", "sale_id", "parcel_id")} for r in rows]}
    return cfg, rows, plan


def frozen_cohort():
    cfg, rows, roster = prepare()
    if read_private_json(PREFIX + "roster.json") != roster:
        raise ValueError("frozen composite roster does not match the local inputs")
    return cfg, rows, roster


def freeze():
    _, _, roster = prepare()
    path = PRIVATE / PREFIX / "roster.json"
    if path.exists():
        if read_private_json(PREFIX + "roster.json") != roster:
            raise ValueError("refusing to replace the frozen composite roster")
    else:
        write_private_json(path, roster)
    print("Frozen composite roster:", roster["planned"], "; all prior roster keys excluded:",
          sum(roster["excluded_cohort_sizes"].values()), flush=True)


def audit():
    cfg, rows, roster = frozen_cohort()
    registration = read_private_json(PREFIX + "registration.json")
    if registration["roster_sha256"] != signature(roster):
        raise ValueError("comparison registration does not match the frozen roster")
    path = PRIVATE / PREFIX / "audit.json"
    marker = path.with_name("audit-started")
    with marker.open("x") as handle:
        handle.write("geoshift.composite-roster/v1\n")
    if path.exists():
        raise ValueError("refusing to replace a composite audit receipt")
    receipt = {"schema": "geoshift.qa-audit/v1", "roster_sha256": signature(roster),
               "decisions": {}, "requests": 0}
    audit_candidates(roster["candidate_keys"], cfg["markets"], receipt,
                     lambda value: write_private_json(path, value))
    accepted = accepted_subset(roster, rows, receipt)
    print("Composite metadata audit:", len(accepted), "accepted;",
          len(rows) - len(accepted), "quarantined", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("freeze", "audit"))
    args = parser.parse_args()
    (freeze if args.step == "freeze" else audit)()
