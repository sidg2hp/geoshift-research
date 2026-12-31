"""Conservative DVF development cohort and point-in-time checks.

Fine geometry and transaction records never leave the ignored private worktree.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "private" / "dev-pilot"
CONFIG = ROOT / "configs" / "pilot-dev.json"
REQUIRED = {
    "id_mutation", "date_mutation", "numero_disposition", "nature_mutation",
    "valeur_fonciere", "type_local", "id_parcelle", "code_commune",
    "surface_reelle_bati", "nombre_pieces_principales", "latitude", "longitude",
}
PREDICTORS = ("area_m2", "rooms", "longitude", "latitude")


def read_config(path=CONFIG):
    cfg = json.loads(Path(path).read_text())
    actual = {name:(v["department"],v["commune"],v["bounds"]) for name,v in cfg["markets"].items()}
    expected = {
        "Nantes": ("44","44109",[-1.75,47.05,-1.35,47.4]),
        "Toulouse": ("31","31555",[1.25,43.45,1.65,43.8]),
        "Bordeaux": ("33","33063",[-.8,44.65,-.4,45.05]),
    }
    if cfg["study"] != "development_only" or cfg["source_year"] != 2024 or actual != expected:
        raise ValueError("Pilot supports only the pinned development communes, geography, and vintage.")
    if cfg["lead_days"] != 7 or cfg["max_rows_per_market"] != 160:
        raise ValueError("Lead and sample bounds must match the pinned development protocol.")
    return cfg


def finite(x):
    f = float(x)
    if not math.isfinite(f):
        raise ValueError("not finite")
    return f


def derive_sale(members, market, city, year, lead_days):
    if len(members) != 1:
        return "multirow_mutation_quarantine", None
    r = members[0]
    if r["nature_mutation"] != "Vente":
        return "not_ordinary_sale", None
    if r["type_local"] != "Maison":
        return "not_house", None
    if not r["numero_disposition"] or not r["id_parcelle"] or not r["id_mutation"]:
        return "missing_identifiers", None
    if r["code_commune"] != city["commune"]:
        return "wrong_commune", None
    try:
        sale_day = date.fromisoformat(r["date_mutation"])
        if sale_day.year != year:
            return "unexpected_sale_year", None
        price = finite(r["valeur_fonciere"])
        area = finite(r["surface_reelle_bati"])
        rooms = finite(r["nombre_pieces_principales"])
        lon = finite(r["longitude"])
        lat = finite(r["latitude"])
    except (TypeError, ValueError):
        return "invalid_or_missing_fields", None
    w, s, e, n = city["bounds"]
    if not (w <= lon <= e and s <= lat <= n):
        return "out_of_plausible_bounds", None
    if not (10_000 <= price <= 5_000_000 and 12 <= area <= 600 and 1 <= rooms <= 18 and rooms.is_integer()):
        return "outside_fixed_pilot_support", None
    return "eligible", {
        "sale_id": f'{city["department"]}:{r["id_mutation"]}',
        "parcel_id": r["id_parcelle"],
        "market": market,
        "role": "development",
        "sale_day": sale_day.isoformat(),
        "t0": (sale_day - timedelta(days=lead_days)).isoformat(),
        "price_eur": price,
        "area_m2": area,
        "rooms": int(rooms),
        "longitude": lon,
        "latitude": lat,
    }


def rank_key(s):
    # Used only as deterministic sampling tie-break, never to anonymize release records.
    return hashlib.sha256(s.encode()).hexdigest()


def choose_sample(rows, cap):
    # Keep at most one sale per parcel without looking at price beyond the fixed eligibility rule.
    keep = {}
    for row in sorted(rows, key=lambda r: rank_key("parcel-dedup-v1:" + r["sale_id"])):
        keep.setdefault(row["parcel_id"], row)
    candidates = sorted(keep.values(), key=lambda r: rank_key("sample-v1:" + r["sale_id"]))
    return candidates[:cap], len(rows) - len(candidates)


def extract_sales(raw, market, city, year, lead_days, cap):
    groups = defaultdict(list)
    listed, missing_mutation = 0, 0
    with gzip.open(raw, "rt", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if REQUIRED.difference(reader.fieldnames or []):
            raise ValueError("DVF source schema did not match; inspect its version before use.")
        # Need all rows from a target-commune mutation before judging cardinality.
        # Track minimum required fields only; addresses are not copied into extracted records.
        target_ids = {r["id_mutation"] for r in reader
                      if r["code_commune"] == city["commune"] and r["id_mutation"]}
    with gzip.open(raw, "rt", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            listed += (r["code_commune"] == city["commune"])
            missing_mutation += (r["code_commune"] == city["commune"] and not r["id_mutation"])
            if r["id_mutation"] in target_ids:
                groups[r["id_mutation"]].append({k: r[k] for k in REQUIRED})
    outcomes, eligible = Counter(), []
    for members in groups.values():
        reason, row = derive_sale(members, market, city, year, lead_days)
        outcomes[reason] += 1
        if row is not None:
            eligible.append(row)
    sample, repeat_cut = choose_sample(eligible, cap)
    return sample, {
        "source_rows_in_commune": listed, "rows_missing_mutation": missing_mutation,
        "grouped_mutations": len(groups), "exclusions_and_eligibility": dict(outcomes),
        "eligible_repeated_parcels_removed": repeat_cut, "sample": len(sample),
    }


def utc_datetime(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("acquisition time must include timezone")
    return dt.astimezone(timezone.utc)


def eligible_scene(acquired, t0):
    # Whole UTC-day embargo before t0, in addition to the seven-day sale lead.
    # This narrows date-only capture eligibility but does not establish availability.
    dt = utc_datetime(acquired)
    boundary = datetime.combine(date.fromisoformat(t0), datetime.min.time(), timezone.utc)
    return boundary - timedelta(days=180) <= dt < boundary - timedelta(days=1)


def validate_rows(rows, cfg):
    sales, parcels = set(), set()
    for r in rows:
        if r["market"] not in cfg["markets"] or r["role"] != "development":
            raise ValueError("non-development record in pilot")
        deadline = date.fromisoformat(r["sale_day"]) - timedelta(days=cfg["lead_days"])
        if date.fromisoformat(r["t0"]) != deadline:
            raise ValueError("non-conforming t0")
        if r["sale_id"] in sales or r["parcel_id"] in parcels:
            raise ValueError("duplicate sale or parcel")
        sales.add(r["sale_id"])
        parcels.add(r["parcel_id"])
        if r.get("scene_acquired") and not eligible_scene(r["scene_acquired"], r["t0"]):
            raise ValueError("scene availability violates conservative cutoff")
        if r.get("image_features") is not None:
            if (not r.get("scene_id") or not r.get("scene_acquired") or not r.get("chip_key")
                or not r.get("chip_sha256") or r.get("image_qa_accepted") is not True
                or len(r["image_features"]) != 16 or not all(math.isfinite(v) for v in r["image_features"])):
                raise ValueError("image features lack validated dated chip provenance or are nonfinite")
        if not set(PREDICTORS) <= r.keys() or not all(math.isfinite(r[k]) for k in (*PREDICTORS,"price_eur")) or r["price_eur"] <= 0:
            raise ValueError("invalid pilot fields")


def write_private_json(path, obj):
    path = Path(path).resolve()
    if not path.is_relative_to(PRIVATE.resolve()):
        raise ValueError("real-data outputs are restricted to private/dev-pilot")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n")
    tmp.replace(path)


def read_private_json(name):
    path = (PRIVATE / name).resolve()
    if not path.is_relative_to(PRIVATE.resolve()):
        raise ValueError("private dataset path escaped")
    return json.loads(path.read_text())
