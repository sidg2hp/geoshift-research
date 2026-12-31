"""Complete only the censored pairs of the frozen composite coverage run."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import signal
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from .composite_adapter import read_product, read_scene
from .composite_coverage import (ARM_NAMES, BatchStop, compare_one, implementation_digests, pool,
                                 summarize)
from .composite_fixture import MIN_OBSERVATIONS
from .composite_roster import PREFIX, frozen_cohort, signature
from .imagery import MAX_CATALOG_BYTES, MIN_CLEAR, MIN_VALID, ImageReject, ScanProxy, key_for
from .pilot import PRIVATE, read_private_json, write_private_json
from .qa_diagnostic import accepted_subset

SOURCE = PRIVATE / PREFIX
TARGET = PRIVATE / "composite-v1-continuation"
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/COMPOSITE_COVERAGE_CONTINUATION.md"
ASSET_CAP = 640 * 1024**2
SECONDS = 5400


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def archive_cache(original):
    """Use only complete original monthly page sequences verified against their receipts."""
    pages = defaultdict(list)
    for name, spec in original["catalog_pages"].items():
        market, year, month, page = Path(name).stem.split("-")
        path = SOURCE / "catalog" / name
        raw = path.read_bytes()
        if len(raw) != spec["bytes"] or hashlib.sha256(raw).hexdigest() != spec["sha256"]:
            raise ValueError("archived catalog page failed digest verification")
        pages[market, int(year), int(month)].append((int(page), spec["url"], json.loads(raw)))
    cache = {}
    for key, group in pages.items():
        ordered = sorted(group)
        items = []
        for index, (page, _, response) in enumerate(ordered):
            if page != index:
                raise ValueError("archived catalog pages have gaps")
            items.extend(response["features"])
            matched = response.get("context", {}).get("matched")
            next_links = [link["href"] for link in response.get("links", []) if link["rel"] == "next"]
            if index + 1 < len(ordered):
                if next_links != [ordered[index + 1][1]] or (matched is not None and matched <= len(items)):
                    raise ValueError("archived catalog page chain changed")
            elif matched is not None:
                if matched != len(items):
                    raise ValueError("archived catalog page set is incomplete")
            elif next_links:
                raise ValueError("archived catalog page set is incomplete")
        if len({item["id"] for item in items}) != len(items):
            raise ValueError("archived catalog has duplicate items")
        cache[key] = items
    return cache


def input_state():
    cfg, rows, roster = frozen_cohort()
    audit = read_private_json(PREFIX + "audit.json")
    original = read_private_json(PREFIX + "coverage-manifest.json")
    summary = read_private_json(PREFIX + "summary.json")
    original_reg = read_private_json(PREFIX + "registration.json")
    eligible = {key_for(row): row for row in accepted_subset(roster, rows, audit)}
    attempts = original["attempts"]
    if (original["status"] != "stopped" or original["stop_reason"] != "asset_byte_budget"
            or original["registration_sha256"] != signature(original_reg)
            or original["audit_sha256"] != signature(audit)
            or original_reg["implementation_sha256"] != implementation_digests()
            or not attempts.keys() <= eligible.keys() or summarize(rows, audit, original) != summary):
        raise ValueError("original run or implementation no longer matches receipts")
    todo = [key for key in eligible if not all(arm in attempts.get(key, {}) for arm in ARM_NAMES)]
    if (len(eligible), len(todo), summary["overall"]["pairs_resolved"]) != (48, 21, 27):
        raise ValueError("expected 21 unresolved of 48 audited pairs")
    old_files = ["registration.json", "roster.json", "audit.json", "summary.json", "coverage-manifest.json"]
    old_files.extend(str(p.relative_to(SOURCE)) for p in sorted((SOURCE / "selected").glob("*.json")))
    protocol = {"source_sha256": {name: sha(SOURCE / name) for name in old_files},
                "protocol_sha256": sha(PROTOCOL), "continuation_sha256": sha(Path(__file__)),
                "pending_keys": todo, "caps": [ASSET_CAP, MAX_CATALOG_BYTES, SECONDS]}
    return protocol, cfg, rows, audit, original, eligible


class BandMeter:
    """Attribute sequential range reservations to the open raster band."""
    def __init__(self, proxy):
        self.proxy = proxy
        self.by_band = Counter()
        self.band = None
        self.baseline = proxy.bytes

    def flush(self):
        if self.band is not None:
            self.by_band[self.band] += self.proxy.bytes - self.baseline
        self.baseline = self.proxy.bytes
        self.band = None

    def register(self, url, *, size):
        self.flush()
        self.band = Path(urlsplit(url).path).name
        return self.proxy.register(url, size=size)


def qa_counts(spatial, clear):
    return {"spatial_pixels": int(spatial.sum()), "clear_pixels": int(clear.sum()),
            "below_spatial": bool(spatial.mean() < MIN_VALID), "below_clear": bool(clear.mean() < MIN_CLEAR)}


def run(*, state=input_state, target=TARGET, asset_cap=ASSET_CAP, seconds=SECONDS,
        archives=None, selected_receipts=None, metadata_spent=0):
    import numpy as np

    protocol, cfg, rows, audit, original, eligible = state()
    if read_private_json(target.name + "/registration.json")["contract"] != protocol:
        raise ValueError("continuation preregistration drift")
    cache = archive_cache(original) if archives is None else archives
    cache["_reserved"] = metadata_spent
    with (target / "started").open("x") as handle:
        handle.write("geoshift.composite-continuation/v1\n")
    (target / "catalog").mkdir()
    products = target / "products"
    shutil.copytree(SOURCE / "products", products)
    current = {"status": "running", "attempts": {}, "catalog_pages": {},
               "registration_sha256": sha(target / "registration.json")}
    manifest_path = target / "manifest.json"

    def save_page(key, page, url, body):
        market, year, month = key
        path = target / "catalog" / f"{market}-{year}-{month:02d}-{page}.json"
        with path.open("xb") as handle:
            handle.write(body)
        current["catalog_pages"][path.name] = {
            "url": url, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}

    def time_limit(signum, _frame):
        raise BatchStop("elapsed_time_cap" if signum == signal.SIGALRM else "interrupted_sigterm")

    previous = signal.signal(signal.SIGALRM, time_limit)
    previous_term = signal.signal(signal.SIGTERM, time_limit)
    began = time.monotonic()
    with ScanProxy(asset_cap, pin_objects=True) as proxy:
        proxy.versions.update(original["asset_etags"])
        meter = BandMeter(proxy)

        def save():
            current.update(asset_range_bytes_reserved=proxy.bytes,
                           catalog_and_product_bytes_budgeted=cache.get("_reserved", 0) - metadata_spent,
                           elapsed_seconds=round(time.monotonic() - began, 2))
            write_private_json(manifest_path, current)

        signal.alarm(seconds - 5)
        try:
            save()
            for index, key in enumerate(protocol["pending_keys"], 1):
                row = eligible[key]
                before = original["attempts"].get(key, {})
                entry = {"scene_reads_started": 0, "scene_reads_completed": 0, "scene_qa": []}
                current["attempts"][key] = entry
                save()
                selected = pool(row, cfg["markets"][row["market"]], cache, save_page)
                if before and selected != (selected_receipts[key] if selected_receipts is not None else
                                           read_private_json(PREFIX + "selected/" + key + ".json")):
                    raise BatchStop("original_selected_pool_mismatch")
                entry["selected"] = [{"id": item["id"], "acquired": item["properties"]["datetime"]}
                                     for item in selected]
                write_private_json(target / "selected" / (key + ".json"), selected)
                save()
                observations = []

                def read(item):
                    product = read_product(item, cache, products)
                    try:
                        observation = read_scene(row, item, meter, product)
                    finally:
                        meter.flush()
                    observations.append(observation)
                    entry["scene_qa"].append(qa_counts(observation[1], observation[2]))
                    return observation

                compare_one(entry, selected, read, save)
                for arm in ARM_NAMES:
                    if arm in before and before[arm] != entry.get(arm):
                        del entry[arm]
                        raise BatchStop("known_arm_reproduction_mismatch")
                if len(observations) >= MIN_OBSERVATIONS and len({obs[3] for obs in observations}) == 1:
                    support = np.stack([obs[1] for obs in observations]).sum(axis=0) >= MIN_OBSERVATIONS
                    clear = np.stack([obs[2] for obs in observations]).sum(axis=0) >= MIN_OBSERVATIONS
                    if entry["composite"]["reason"].startswith("fixed_qa"):
                        entry["composite_qa"] = qa_counts(support, clear)
                save()
                if index % 3 == 0 or index == len(protocol["pending_keys"]):
                    print("Continuation pairs processed:", index, "of", len(protocol["pending_keys"]),
                          "; reserved range bytes:", proxy.bytes, flush=True)
            current["status"] = "completed"
        except (BatchStop, ImageReject, URLError, OSError, KeyError, ValueError, TypeError) as exc:
            current["status"] = "stopped"
            if proxy.fatal_status is not None:
                current["stop_reason"] = "asset_http_" + str(proxy.fatal_status)
            elif proxy.budget_exhausted:
                current["stop_reason"] = "asset_byte_budget"
            elif isinstance(exc, HTTPError):
                current["stop_reason"] = "source_http_" + str(exc.code)
            elif isinstance(exc, (BatchStop, ImageReject)):
                current["stop_reason"] = str(exc)
            else:
                current["stop_reason"] = "source_or_integrity_error_" + type(exc).__name__
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
            signal.signal(signal.SIGTERM, previous_term)
            current["asset_etags"] = proxy.versions
            current["range_bytes_by_band"] = dict(meter.by_band)
            save()

    merged = {**current, "attempts": original["attempts"].copy()}
    known_mismatch = current.get("stop_reason") == "known_arm_reproduction_mismatch"
    continued = current["attempts"]
    for key, entry in continued.items():
        previous_entry = original["attempts"].get(key, {})
        if known_mismatch and any(arm in previous_entry and arm not in entry for arm in ARM_NAMES):
            continue
        merged["attempts"][key] = {**entry, **{arm: previous_entry[arm] for arm in ARM_NAMES
                                             if arm in previous_entry}}
    for metric in ("asset_range_bytes_reserved", "catalog_and_product_bytes_budgeted", "elapsed_seconds"):
        merged[metric] += original[metric]
    result = summarize(rows, audit, merged)
    # Physical work is reported per invocation. The merged scene counters
    # would silently drop the earlier work on the overlapping partial sale.
    work = {name: result.pop(name) for name in ("scene_reads_started", "scene_reads_completed",
                                                "unique_read_sensing_dates_utc", "largest_read_sensing_date_cluster")}
    continuation_qa = summarize([eligible[k] for k in protocol["pending_keys"]], audit, current)
    write_private_json(target / "summary.json", {"merged": result, "continuation": continuation_qa,
        "range_bytes_by_band": current["range_bytes_by_band"], "resolved_pairs_reused": len(eligible) - len(protocol["pending_keys"]),
        "merged_logical_scene_counts": work})
    print("Merged aggregate:", json.dumps(result["overall"], sort_keys=True), flush=True)
    print("Continuation status:", current["status"], current.get("stop_reason", ""),
          "; range reservations:", dict(meter.by_band), flush=True)
    return current["status"] == "completed"


def register():
    contract, *_, original, _ = input_state()
    archive_cache(original)
    TARGET.mkdir()
    write_private_json(TARGET / "registration.json", {
        "registered_utc": datetime.now(timezone.utc).isoformat(), "contract": contract})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("register", "run"))
    args = parser.parse_args()
    if args.step == "register":
        register()
    else:
        raise SystemExit(0 if run() else 1)
