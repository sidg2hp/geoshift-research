"""Recover the registered MODIS source audit with pinned reusable HTTP ranges."""
import argparse
import json
from pathlib import Path

from . import modis_cog_transport, modis_pixel_panel as panel
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-pixel-panel-v1-recovery"
ORIGINAL = panel.OUT
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_PIXEL_RECOVERY.md"
UNRESOLVED = {"range_unresolved", "range_budget", "provider_access"}


def register(base):
    original = ORIGINAL / "registration.json"
    if json.loads(original.read_text()) != base:
        raise ValueError("original pixel acquisition registration changed")
    seasons = {year: ORIGINAL / f"{year}.json" for year in panel.YEARS}
    digest = panel.digest
    parent = {"registration": digest(original),
              "checkpoints": {str(year): digest(path) for year, path in seasons.items() if path.exists()}}
    registration = {**base, "original": parent, "recovery_protocol": digest(PLAN),
                    "recovery_code": digest(Path(__file__)), "transport_code": digest(Path(modis_cog_transport.__file__))}
    path = OUT / "registration.json"
    if not path.exists():
        write_private_json(path, registration)
    if json.loads(path.read_text()) != registration:
        raise ValueError("pixel recovery registration changed")
    for year, original_state in seasons.items():
        checkpoint = OUT / f"{year}.json"
        if checkpoint.exists() or not original_state.exists():
            continue
        saved = json.loads(original_state.read_text())
        if (saved["registration"] != parent["registration"] or saved["year"] != year
                or not saved["results"].keys() <= set(base["county_keys"])):
            raise ValueError("invalid original pixel checkpoint")
        reused = {key: value for key, value in saved["results"].items() if value["status"] not in UNRESOLVED}
        write_private_json(checkpoint, {"year": year, "registration": digest(path), "results": reused,
                           "reserved_bytes": 0, "original_checkpoint_bytes": saved["reserved_bytes"],
                           "reused_results": len(reused)})
    return registration


def main():
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("operation", choices=("register", "audit", "summarize"))
    options.add_argument("--year", type=int, choices=panel.YEARS)
    args = options.parse_args()
    base, projected, by_year, receipts = panel.load_design()
    if args.operation != "register" and not (OUT / "registration.json").exists():
        raise ValueError("register the recovery before requesting ranges")
    contract = register(base)
    panel.OUT = OUT
    panel.ScanProxy = lambda budget, pin_objects: modis_cog_transport.ModisRanges(budget)
    if args.operation == "audit":
        if args.year is None:
            options.error("audit requires --year")
        panel.audit_year(args.year, contract, projected, by_year, receipts)
    if args.operation == "summarize":
        panel.summarize(contract)


if __name__ == "__main__":
    main()
