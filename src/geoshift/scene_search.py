"""Bounded development QA comparison of newest-only and first passing scene."""
import argparse
from collections import Counter
from datetime import date, datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import shutil
import signal
import time
from urllib.error import HTTPError, URLError
import xml.etree.ElementTree as ET

from .benchmark import cell
from .composite_adapter import RASTER_ENV, radiometry, read_product, read_scene, verify_grid
from .composite_continuation import SOURCE, archive_cache
from .composite_coverage import BatchStop, implementation_digests, pool
from .composite_roster import frozen_cohort, signature
from .imagery import SIZE, ImageReject, ScanProxy, band_metadata, key_for, qa_for, qa_pass
from .pilot import PRIVATE, read_config, read_private_json, validate_rows, write_private_json
from .qa_audit import audit_candidates
from .qa_diagnostic import accepted_subset
from .qa_roster import frozen_candidates, select

ROOT = PRIVATE / "scene-search-v1"
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/SCENE_SEARCH_PREREGISTRATION.md"
ASSET_CAP = 192 * 1024**2
META_CAP = 32 * 1024**2
SECONDS = 3600


def roster():
    cfg, expanded, candidates, sources = frozen_candidates()
    _, composite, _ = frozen_cohort()
    lookup = {row["sale_id"]: row for row in candidates}
    diagnostic = [lookup[r["sale_id"]] for r in
                  read_private_json("qa-diagnostic-v1/roster.json")["candidate_keys"]]
    excluded = expanded + composite + diagnostic
    rows = select(candidates, excluded, ranking=lambda r: hashlib.sha256(
        ("geoshift-scene-search-v1:" + r["sale_id"]).encode()).hexdigest())[:24]
    validate_rows(excluded + rows, cfg)
    counts = Counter((r["market"], (date.fromisoformat(r["sale_day"]).month - 1) // 3) for r in rows)
    if len(excluded) != 192 or len(counts) != 12 or set(counts.values()) != {2}:
        raise ValueError("frozen development strata or exclusions are inconsistent")
    return rows, {"candidate_keys": [{k: r[k] for k in ("market", "sale_day", "sale_id", "parcel_id")}
                                    for r in rows], "raw_source_sha256": sources,
                  "excluded_sha256": signature(sorted((r["sale_id"], r["parcel_id"]) for r in excluded))}


def contract():
    return {"protocol": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
            "code": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "helpers": implementation_digests(),
            "archive_helper": hashlib.sha256(Path(__file__).with_name("composite_continuation.py").read_bytes()).hexdigest(),
            "caps": [ASSET_CAP, META_CAP, SECONDS]}


def upper_bound(row, item, proxy, product):
    import numpy as np
    import rasterio as rio
    from rasterio.warp import Resampling, reproject, transform
    from rasterio.windows import Window, bounds, from_bounds

    radiometry(item, product)
    with rio.Env(**RASTER_ENV):
        url, spec = band_metadata(item, "red")
        with rio.open(proxy.register(url, size=item["assets"]["red"]["file:size"])) as red:
            verify_grid(red, item, "red", spec)
            crs, grid = red.crs, red.transform
            xs, ys = transform("EPSG:4326", crs, [row["longitude"]], [row["latitude"]])
            rr, cc = red.index(xs[0], ys[0])
            w = Window(cc - SIZE // 2, rr - SIZE // 2, SIZE, SIZE)
            raw = red.read(1, window=w, masked=True)
            if raw.shape != (SIZE, SIZE):
                raise ImageReject("outside_native_full_footprint")
            valid = ~np.ma.getmaskarray(raw) & (raw.data != spec["nodata"])
            chip_grid = red.window_transform(w)
        url, spec = band_metadata(item, "scl")
        with rio.open(proxy.register(url, size=item["assets"]["scl"]["file:size"])) as scl:
            verify_grid(scl, item, "scl", spec)
            if scl.crs != crs or scl.transform != grid * rio.Affine.scale(2):
                raise ImageReject("scl_off_optical_grid")
            sw = from_bounds(*bounds(w, grid), scl.transform)
            left, top = math.floor(sw.col_off), math.floor(sw.row_off)
            right, bottom = math.ceil(sw.col_off + sw.width), math.ceil(sw.row_off + sw.height)
            if left < 0 or top < 0 or right > scl.width or bottom > scl.height:
                raise ImageReject("scl_off_native_footprint")
            w20 = Window(left, top, right-left, bottom-top)
            raw = scl.read(1, window=w20, masked=True).filled(0)
            aligned = np.zeros((SIZE, SIZE), dtype=np.uint8)
            reproject(raw, aligned, src_transform=scl.window_transform(w20), src_crs=crs,
                      dst_transform=chip_grid, dst_crs=crs, src_nodata=0, dst_nodata=0,
                      resampling=Resampling.nearest)
    return qa_for(aligned, [valid])[1]


def outcomes(rows, manifest):
    groups = {}
    accepted_cells = {}
    for row in rows:
        market = row["market"]
        counts = groups.setdefault(market, Counter())
        cell_set = accepted_cells.setdefault(market, set())
        counts["audited"] += 1
        entry = manifest["attempts"].get(key_for(row), {})
        for arm in ("newest", "search"):
            counts[f"{arm}_{entry.get(arm, 'censored')}"] += 1
        if entry.get("search") == "accepted":
            counts[f"rank_{entry['rank']}"] += 1
            cell_set.add(cell(row))
    for market, counts in groups.items():
        counts["search_cells"] = len(accepted_cells[market])
    go = (len(groups) == 3 and manifest["status"] == "completed"
          and all(c["search_accepted"] >= 4 and c["search_cells"] >= 3 for c in groups.values()))
    return {"by_commune": groups, "scaled_pilot_gate": go, "status": manifest["status"],
            "stop_reason": manifest.get("stop_reason"),
            "asset_reserved": manifest["asset_reserved"], "metadata_budgeted": manifest["metadata_budgeted"]}


def run(rows, *, target=ROOT, prior=None, asset_cap=ASSET_CAP, seconds=SECONDS):
    original = read_private_json("composite-v1/coverage-manifest.json")
    cache = archive_cache(original)
    # Existing catalog helper uses 64 MiB. Start with this offset so its
    # shared product/catalog accounting enforces 32 MiB incremental.
    offset = 32 * 1024**2
    cache["_reserved"] = offset
    with (target / "imagery-started").open("x") as handle:
        handle.write("scene-search-v1\n")
    products = target / "products"
    shutil.copytree(SOURCE / "products", products)
    (target / "catalog").mkdir()
    cfg = read_config()
    baseline = {} if prior is None else prior["attempts"]
    manifest = {"status": "running", "attempts": {}, "catalog": {}}

    def save_page(key, page, url, body):
        name = "-".join(map(str, (*key, page))) + ".json"
        with (target / "catalog" / name).open("xb") as handle:
            handle.write(body)
        manifest["catalog"][name] = {"url": url, "sha256": hashlib.sha256(body).hexdigest()}

    def stop(signum, _frame):
        raise BatchStop("elapsed_time_cap" if signum == signal.SIGALRM else "interrupted")

    signal.signal(signal.SIGALRM, stop)
    signal.signal(signal.SIGTERM, stop)
    begun = time.monotonic()
    with ScanProxy(asset_cap, pin_objects=True) as proxy:
        proxy.versions.update(original["asset_etags"])

        def save():
            manifest.update(asset_reserved=proxy.bytes, metadata_budgeted=cache["_reserved"]-offset,
                            elapsed_seconds=round(time.monotonic()-begun, 2))
            write_private_json(target / "manifest.json", manifest)

        signal.alarm(seconds-5)
        try:
            save()
            for index, row in enumerate(rows, 1):
                key = key_for(row)
                entry = {"decisions": []}
                manifest["attempts"][key] = entry
                old = baseline.get(key, {})
                if "search" in old:
                    del manifest["attempts"][key]
                    continue
                selected = pool(row, cfg["markets"][row["market"]], cache, save_page)
                if old and selected != read_private_json(ROOT.name+"/selected/"+key+".json"):
                    raise BatchStop("prior_scene_selection_changed")
                write_private_json(target / "selected" / (key+".json"), selected)
                save()
                for rank, item in enumerate(selected, 1):
                    before = proxy.bytes
                    result = {"rank": rank}
                    try:
                        product = read_product(item, cache, products)
                        upper = upper_bound(row, item, proxy, product)
                        result["upper"] = upper
                        if qa_pass(upper):
                            full = read_scene(row, item, proxy, product)[4]
                            if full["clear"] > upper["clear"] or full["spatial_valid"] > upper["spatial_valid"]:
                                raise BatchStop("mask_upper_bound_violation")
                            result["full"] = full
                            result["state"] = "accepted" if qa_pass(full) else "rejected"
                        else:
                            result["state"] = "rejected"
                    except (ImageReject, ET.ParseError, KeyError, ValueError, TypeError) as exc:
                        if str(exc) in ("catalog_overall_byte_budget", "product_metadata_transport"):
                            raise BatchStop(str(exc)) from None
                        result.update(state="rejected", reason=str(exc) if isinstance(exc, ImageReject) else
                                      "malformed_scene_metadata")
                    result["asset_reserved"] = proxy.bytes-before
                    old_decisions = old.get("decisions", [])
                    if rank <= len(old_decisions):
                        previous = old_decisions[rank - 1]
                        if {k: v for k, v in result.items() if k != "asset_reserved"} != {
                                k: v for k, v in previous.items() if k != "asset_reserved"}:
                            raise BatchStop("prior_qa_decision_changed")
                    entry["decisions"].append(result)
                    if rank == 1:
                        entry["newest"] = result["state"]
                    if result["state"] == "accepted":
                        entry.update(search="accepted", rank=rank)
                        break
                    save()
                entry.setdefault("newest", "rejected")
                entry.setdefault("search", "rejected")
                save()
                if index % 4 == 0:
                    print("Processed development sales:", index, "; reserved:", proxy.bytes, flush=True)
            manifest["status"] = "completed"
        except (BatchStop, ImageReject, URLError, OSError, KeyError, ValueError, TypeError) as exc:
            manifest["status"] = "stopped"
            manifest["stop_reason"] = ("asset_byte_budget" if proxy.budget_exhausted else
                                       f"asset_http_{proxy.fatal_status}" if proxy.fatal_status else
                                       f"http_{exc.code}" if isinstance(exc, HTTPError) else
                                       str(exc) if isinstance(exc, (BatchStop, ImageReject)) else type(exc).__name__)
        finally:
            signal.alarm(0)
            manifest["asset_etags"] = proxy.versions
            save()
            merged = {**manifest, "attempts": {**baseline, **manifest["attempts"]}}
            for key, old in baseline.items():
                new = merged["attempts"][key]
                for arm in ("newest", "search"):
                    if arm in old:
                        new[arm] = old[arm]
            result = outcomes(rows, merged)
            write_private_json(target / "summary.json", result)
            print(json.dumps(result, sort_keys=True), flush=True)
    return manifest["status"] == "completed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("register", "audit-run"))
    args = parser.parse_args()
    rows, plan = roster()
    registration = {"contract": contract(), "roster_sha256": signature(plan)}
    if args.step == "register":
        ROOT.mkdir()
        write_private_json(ROOT / "roster.json", plan)
        write_private_json(ROOT / "registration.json", {
            **registration, "registered_utc": datetime.now(timezone.utc).isoformat()})
        print("Registered 24 parcel-disjoint sales in 12 strata.")
        return
    saved = read_private_json(ROOT.name + "/registration.json")
    if any(saved[k] != v for k, v in registration.items()) or read_private_json(ROOT.name+"/roster.json") != plan:
        raise ValueError("frozen field experiment inputs changed")
    with (ROOT / "audit-started").open("x") as handle:
        handle.write("scene-search-v1\n")
    receipt = {"schema": "geoshift.qa-audit/v1", "roster_sha256": signature(plan), "decisions": {}, "requests": 0}
    def audit_timeout(_signum, _frame):
        raise BatchStop("audit_elapsed_cap")

    signal.signal(signal.SIGALRM, audit_timeout)
    signal.alarm(900)
    try:
        audit_candidates(plan["candidate_keys"], read_config()["markets"], receipt,
                         lambda value: write_private_json(ROOT/"audit.json", value))
    finally:
        signal.alarm(0)
    accepted = accepted_subset(plan, rows, receipt)
    print("Metadata audit closed:", len(accepted), "of", len(rows), flush=True)
    raise SystemExit(0 if run(accepted) else 1)


if __name__ == "__main__":
    main()
