"""Recover a terminated continuation under its remaining registered budgets."""
import argparse
import json
from pathlib import Path

from . import composite_continuation as continuation
from .composite_coverage import ARM_NAMES
from .imagery import MAX_CATALOG_BYTES
from .pilot import write_private_json

ORIGINAL = continuation.SOURCE
INTERRUPTED = continuation.TARGET
RECOVERY = ORIGINAL.with_name("composite-v1-recovery")


def load(path):
    return json.loads(path.read_text())


def prepare():
    # Revalidate original inputs and the exact interrupted executable even
    # though the recovery has its own code and preregistration hashes.
    original_contract, cfg, rows, audit, original, eligible = continuation.input_state()
    first = load(INTERRUPTED / "registration.json")["contract"]
    if (first["source_sha256"] != original_contract["source_sha256"]
            or first["pending_keys"] != original_contract["pending_keys"]
            or first["continuation_sha256"] != continuation.sha(INTERRUPTED / "registered-program.py")):
        raise ValueError("interrupted registration inputs changed")
    stopped = load(INTERRUPTED / "manifest.json")
    if (stopped["status"], stopped["stop_reason"], stopped["elapsed_seconds"]) != ("stopped", "elapsed_time_cap", 262.92):
        raise ValueError("unexpected interruption receipt")
    all_before = original["attempts"].copy()
    selected = {}
    for key, entry in stopped["attempts"].items():
        earlier = all_before.get(key, {})
        if any(arm in earlier and arm in entry and earlier[arm] != entry[arm] for arm in ARM_NAMES):
            raise ValueError("earlier known decision changed")
        all_before[key] = {**entry, **{arm: earlier[arm] for arm in ARM_NAMES if arm in earlier}}
        selected[key] = load(INTERRUPTED / "selected" / (key + ".json"))
    pending = [key for key in eligible if not all(arm in all_before.get(key, {}) for arm in ARM_NAMES)]
    if len(pending) != 19 or selected.keys() & set(pending) == set():
        raise ValueError("unexpected set of 19 incomplete pairs")
    archives = continuation.archive_cache(original)
    # The stopped invocation used only original monthly pages.
    if stopped["catalog_pages"]:
        raise ValueError("unexpected extra catalog pages in interrupted continuation")
    combined = {**original, "attempts": all_before, "asset_etags": stopped["asset_etags"]}
    for metric in ("asset_range_bytes_reserved", "catalog_and_product_bytes_budgeted", "elapsed_seconds"):
        combined[metric] += stopped[metric]

    byte_cap = continuation.ASSET_CAP - stopped["asset_range_bytes_reserved"]
    seconds = int(continuation.SECONDS - stopped["elapsed_seconds"])
    contract = {**original_contract, "pending_keys": pending, "caps": [
        byte_cap, MAX_CATALOG_BYTES - stopped["catalog_and_product_bytes_budgeted"], seconds],
        "recovery_sha256": continuation.sha(Path(__file__)),
        "interrupted_registration_sha256": continuation.sha(INTERRUPTED / "registration.json"),
        "interrupted_manifest_sha256": continuation.sha(INTERRUPTED / "manifest.json"),
        "interrupted_selected_sha256": {p.name: continuation.sha(p)
                                        for p in sorted((INTERRUPTED / "selected").glob("*.json"))}}
    return (contract, cfg, rows, audit, combined, eligible), archives, selected, stopped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("register", "run"))
    args = parser.parse_args()
    state, archives, choices, interrupted = prepare()
    contract = state[0]
    if args.step == "register":
        from datetime import datetime, timezone

        RECOVERY.mkdir()
        write_private_json(RECOVERY / "registration.json", {
            "registered_utc": datetime.now(timezone.utc).isoformat(), "contract": contract})
    else:
        raise SystemExit(0 if continuation.run(state=lambda: state, target=RECOVERY,
            asset_cap=contract["caps"][0], seconds=contract["caps"][2], archives=archives,
            selected_receipts=choices, metadata_spent=interrupted["catalog_and_product_bytes_budgeted"]) else 1)


if __name__ == "__main__":
    main()
