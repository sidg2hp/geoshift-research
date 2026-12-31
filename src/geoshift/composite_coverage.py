"""One-shot, acquisition-only paired imagery coverage for the frozen development cohort."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import signal
import time
from urllib.error import HTTPError, URLError
import xml.etree.ElementTree as ET

from .composite_adapter import read_product, read_scene
from .composite_fixture import (WINDOW_DAYS, InsufficientCompositeSupport, Scene, common_grid_median,
                                select_scenes)
from .composite_roster import PREFIX, frozen_cohort, signature
from .imagery import (ASSETS, COLLECTION, MAX_CATALOG_BYTES, MAX_TOTAL_ASSET, ImageReject, ScanProxy,
                      get_month, key_for, qa_pass, supports_native_chip)
from .pilot import PRIVATE, read_private_json, utc_datetime, write_private_json
from .qa_diagnostic import accepted_subset

ARM_NAMES = ("single", "composite")
CAP_SECONDS = 3600
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/COMPOSITE_COVERAGE_PREREGISTRATION.md"


class BatchStop(Exception):
    """Shared budget or source failed before the paired outcome was observed."""


def pool(row, city, cache, save_page):
    t0 = date.fromisoformat(row["t0"])
    first = (t0 - timedelta(days=WINDOW_DAYS)).replace(day=1)
    last = (t0 - timedelta(days=2)).replace(day=1)
    items = {}
    month = first
    while month <= last:
        for item in get_month(row["market"], month, city, cache, save_page=save_page):
            key = item["id"]
            if key in items and item != items[key]:
                raise BatchStop("conflicting_catalog_item")
            items[key] = item
        month = (month + timedelta(days=32)).replace(day=1)

    selected = []
    for key, item in items.items():
        bounds = item.get("bbox", [])
        eligible = (item["collection"] == COLLECTION and len(bounds) == 4
                    and bounds[0] <= row["longitude"] <= bounds[2]
                    and bounds[1] <= row["latitude"] <= bounds[3]
                    and all(band in item["assets"] for band in ASSETS)
                    and all(supports_native_chip(row, item, band) for band in ("red", "scl")))
        selected.append(Scene(key, item["properties"]["datetime"], eligible))
    return [items[s.id] for s in select_scenes(selected, row["t0"])]


def record_arm(entry, arm, state, reason):
    entry[arm] = {"state": state, "reason": reason}


def compare_one(entry, items, read, save):
    """Read a frozen list once and share the newest read with the single-scene arm."""
    if not items:
        for arm in ARM_NAMES:
            record_arm(entry, arm, "rejected", "no_eligible_scene")
        save()
        return

    if len(items) == 1:
        record_arm(entry, "composite", "rejected", "fewer_than_two_sensing_days")
        save()
    observations = []
    for index, item in enumerate(items):
        entry["scene_reads_started"] += 1
        save()
        try:
            observation = read(item)
        except (ImageReject, ET.ParseError, KeyError, ValueError, TypeError) as exc:
            if isinstance(exc, ImageReject):
                reason = str(exc)
            else:
                reason = "malformed_scene_metadata"
            if reason in ("catalog_overall_byte_budget", "product_metadata_transport"):
                raise BatchStop(reason) from None
            if index == 0:
                record_arm(entry, "single", "rejected", reason)
            if len(items) > 1:
                record_arm(entry, "composite", "rejected", reason)
            save()
            return
        observations.append(observation)
        entry["scene_reads_completed"] += 1
        if index == 0:
            state, reason = ("accepted", "fixed_qa_pass") if qa_pass(observation[4]) else ("rejected", "fixed_qa_fail")
            record_arm(entry, "single", state, reason)
        save()

    if len(items) < 2:
        return
    grids = [value[3] for value in observations]
    if len(set(grids)) != 1:
        record_arm(entry, "composite", "rejected", "cross_scene_grid_mismatch")
    else:
        import numpy as np

        arrays, spatial, clear = (np.stack([value[i] for value in observations]) for i in range(3))
        try:
            common_grid_median(arrays, spatial, clear, grids)
        except InsufficientCompositeSupport:
            record_arm(entry, "composite", "rejected", "fixed_qa_fail")
        else:
            record_arm(entry, "composite", "accepted", "fixed_qa_pass")
    save()


def summarize(rows, audited, manifest):
    audit_counts = Counter()
    populations = {}
    reasons = {arm: Counter() for arm in ARM_NAMES}
    dates = Counter()
    reads_started = reads_completed = 0
    for row in rows:
        market = row["market"]
        group = populations.setdefault(market, Counter())
        group["planned"] += 1
        audit_state = audited["decisions"][row["sale_id"]]
        audit_counts[audit_state] += 1
        if audit_state != "accepted":
            group["metadata_quarantined"] += 1
            continue
        group["audited_eligible"] += 1
        entry = manifest["attempts"].get(key_for(row), {})
        group["dispatched"] += bool(entry)
        states = []
        for arm in ARM_NAMES:
            decision = entry.get(arm)
            state = decision["state"] if decision else "censored"
            states.append(state)
            group[f"{arm}_{state}"] += 1
            if decision:
                reasons[arm][decision["reason"]] += 1
        if "censored" in states:
            group["pair_censored"] += 1
        else:
            group["pair_" + "_".join(states)] += 1

        started = entry.get("scene_reads_started", 0)
        reads_started += started
        reads_completed += entry.get("scene_reads_completed", 0)
        dates.update(utc_datetime(item["acquired"]).date().isoformat()
                     for item in entry.get("selected", [])[:started])

    total = Counter()
    for group in populations.values():
        total.update(group)
    for group in (*populations.values(), total):
        resolved = group["audited_eligible"] - group["pair_censored"]
        group["pairs_resolved"] = resolved
        group["paired_coverage_difference_pp"] = (
            100 * (group["pair_rejected_accepted"] - group["pair_accepted_rejected"]) / resolved
            if resolved else None
        )
    return {"status": manifest["status"], "stop_reason": manifest.get("stop_reason"),
            "by_commune": populations, "overall": total, "metadata_audit": audit_counts,
            "reasons": reasons, "scene_reads_started": reads_started,
            "scene_reads_completed": reads_completed, "unique_read_sensing_dates_utc": len(dates),
            "largest_read_sensing_date_cluster": max(dates.values(), default=0),
            "asset_range_bytes_reserved": manifest["asset_range_bytes_reserved"],
            "catalog_and_product_bytes_budgeted": manifest["catalog_and_product_bytes_budgeted"],
            "elapsed_seconds": manifest["elapsed_seconds"]}


def start():
    import rasterio

    cfg, rows, roster = frozen_cohort()
    registered = read_private_json(PREFIX + "registration.json")
    audit = read_private_json(PREFIX + "audit.json")
    accepted = accepted_subset(roster, rows, audit)
    if (registered["roster_sha256"] != signature(roster)
            or registered["protocol_sha256"] != hashlib.sha256(PROTOCOL.read_bytes()).hexdigest()
            or registered["implementation_sha256"] != implementation_digests()
            or registered["config_sha256"] != signature(cfg)
            or (registered["asset_cap"], registered["metadata_cap"], registered["seconds_cap"])
            != (MAX_TOTAL_ASSET, MAX_CATALOG_BYTES, CAP_SECONDS)):
        raise ValueError("comparison implementation or frozen protocol changed after registration")
    directory = PRIVATE / PREFIX
    path = directory / "coverage-manifest.json"
    with (directory / "imagery-started").open("x") as marker:
        marker.write("geoshift.composite-coverage/v1\n")
    if path.exists():
        raise ValueError("refusing to replace a coverage manifest")
    (directory / "catalog").mkdir()
    products = directory / "products"
    products.mkdir()
    cache = {}
    manifest = {"schema": "geoshift.composite-coverage/v1", "status": "running",
                "registration_sha256": signature(registered), "audit_sha256": signature(audit),
                "attempts": {}}

    def save_page(key, page, url, body):
        market, year, month = key
        path = directory / "catalog" / f"{market}-{year}-{month:02d}-{page}.json"
        with path.open("xb") as handle:
            handle.write(body)
        manifest.setdefault("catalog_pages", {})[path.name] = {
            "url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}

    def time_limit(_signum, _frame):
        raise BatchStop("elapsed_time_cap")

    previous_handler = signal.signal(signal.SIGALRM, time_limit)
    previous_term = signal.signal(signal.SIGTERM, time_limit)
    begun = time.monotonic()
    with ScanProxy(MAX_TOTAL_ASSET, pin_objects=True) as proxy:
        def save():
            manifest.update(asset_range_bytes_reserved=proxy.bytes,
                            catalog_and_product_bytes_budgeted=cache.get("_reserved", 0),
                            elapsed_seconds=round(time.monotonic() - begun, 2))
            write_private_json(path, manifest)

        signal.alarm(CAP_SECONDS - 5)
        try:
            save()
            for index, row in enumerate(accepted, 1):
                entry = {"scene_reads_started": 0, "scene_reads_completed": 0}
                manifest["attempts"][key_for(row)] = entry
                save()
                items = pool(row, cfg["markets"][row["market"]], cache, save_page)
                entry["selected"] = [{"id": item["id"], "acquired": item["properties"]["datetime"]}
                                     for item in items]
                write_private_json(directory / "selected" / (key_for(row) + ".json"), items)
                save()

                def read(item):
                    product = read_product(item, cache, products)
                    return read_scene(row, item, proxy, product)

                compare_one(entry, items, read, save)
                if index % 6 == 0:
                    print("Coverage outcomes recorded for", index, "audited sales;",
                          proxy.bytes, "range bytes reserved", flush=True)
            manifest["status"] = "completed"
        except (BatchStop, ImageReject, URLError, OSError, rasterio.errors.RasterioError,
                KeyError, ValueError, TypeError) as exc:
            manifest["status"] = "stopped"
            if proxy.fatal_status is not None:
                reason = "asset_http_" + str(proxy.fatal_status)
            elif proxy.budget_exhausted:
                reason = "asset_byte_budget"
            elif isinstance(exc, HTTPError):
                reason = "source_http_" + str(exc.code)
            elif isinstance(exc, (BatchStop, ImageReject)):
                reason = str(exc)
            else:
                reason = "source_or_integrity_error_" + type(exc).__name__
            manifest["stop_reason"] = reason
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous_handler)
            signal.signal(signal.SIGTERM, previous_term)
            manifest["asset_etags"] = proxy.versions.copy()
            save()
            result = summarize(rows, audit, manifest)
            write_private_json(directory / "summary.json", result)
            print("Paired coverage aggregates:", json.dumps(result, sort_keys=True), flush=True)
    return manifest["status"] == "completed"


def implementation_digests():
    names = ("composite_coverage", "composite_adapter", "composite_fixture", "composite_roster",
             "qa_roster", "qa_audit", "qa_diagnostic", "imagery", "pilot", "acquire_dvf", "benchmark")
    return {name: hashlib.sha256(Path(__file__).with_name(name + ".py").read_bytes()).hexdigest()
            for name in names}


def register():
    cfg, _, roster = frozen_cohort()
    path = PRIVATE / PREFIX / "registration.json"
    if path.exists() or any(path.with_name(name).exists() for name in ("audit-started", "imagery-started")):
        raise ValueError("comparison registration is already frozen or work has started")
    write_private_json(path, {"registered_utc": datetime.now(timezone.utc).isoformat(),
                              "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
                              "roster_sha256": signature(roster), "implementation_sha256": implementation_digests(),
                              "config_sha256": signature(cfg), "asset_cap": MAX_TOTAL_ASSET,
                              "metadata_cap": MAX_CATALOG_BYTES, "seconds_cap": CAP_SECONDS})


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("register", "run"))
    args = parser.parse_args()
    if args.step == "register":
        register()
    else:
        raise SystemExit(0 if start() else 1)
