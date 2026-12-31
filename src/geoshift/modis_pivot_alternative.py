"""Freeze the day-161 follow-up and verify its forecast-time archive."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import json
from urllib.request import urlopen

from . import modis_pivot_native_qa as native
from .modis_fresh_sources import freeze

p = native.p
OUT = native.recovery.OUT / "day161-follow-up"
PLAN = p.ROOT / "docs/PIVOT_2025_ALTERNATIVE_WINDOW_PREREGISTRATION.md"
DAYS = (161, 177)


def register():
    source, target = p.register()
    failure = native.OUT / "match-lock.json"
    if p.read(failure)["pre_outcome_support_gate"]:
        raise ValueError("expected preserved day-145 target-gate failure")
    paths = (PLAN, Path(__file__), Path(native.__file__), p.OUT / "registration.json",
             native.OUT / "pixel-summary.json", failure, native.earth.OUT / "inventory.json")
    marker = OUT / "registration.json"
    created = p.read(marker)["frozen_at"] if marker.exists() else datetime.now(timezone.utc).isoformat()
    freeze(marker, {"frozen_at": created, "files": {str(x.relative_to(p.ROOT)): p.digest(x) for x in paths},
                    "source": sorted(source), "target": sorted(target), "days": list(DAYS),
                    "reserve": sorted(p.RESERVED)})
    print("Frozen alternative days", DAYS, "for", len(target), "2025 counties", flush=True)
    return source, target


def timing(keys, years, folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "headers").mkdir(exist_ok=True)
    p.META.OUT, p.META.YEARS, p.META.DOYS = folder, years, DAYS
    old_plan = p.read(p.OUT / "timing.json")["plan"]["2025"]
    original = native.earth.inventory() if years == (2025,) else {}
    geographic, projected = p.inputs.boundaries(keys)
    if years == (2025,):
        day = date(2025, 1, 1) + timedelta(days=176)
        # Use the exact late-season catalog snapshot already audited.
        freeze(folder / f"catalog-{day}.json", p.read(p.OUT / f"catalog-{day}.json"))
    plans, _ = p.META.build_design(geographic, projected)
    receipts = {}
    base = f"{p.META.API}/api/sas/v1/token/{p.META.ACCOUNT}/{p.META.CONTAINER}"
    hrefs = set()
    for year, rows in plans.items():
        for key, row in rows.items():
            if row["status"] != "check_headers":
                continue
            n = len(row["tiles"])
            if year == 2025 and row["items"][n:] != old_plan[key]["items"][n:]:
                raise ValueError("late granule identities differ from the frozen prior run")
            hrefs.update(row["assets"][:n * len(p.META.LAYERS)] if year == 2025 else row["assets"])
    with urlopen(base, timeout=25) as response:
        token = json.load(response)["token"]
    ordered = sorted(hrefs)
    with ThreadPoolExecutor(max_workers=8) as worker:
        receipts.update(zip(ordered, worker.map(lambda href: p.META.timely_headers(href, token), ordered)))
    counts = {}
    for year, rows in plans.items():
        cutoff = datetime(year, 7, 25, tzinfo=timezone.utc)
        for row in rows.values():
            if row["status"] != "check_headers":
                continue
            n = len(row["tiles"])
            headers = [receipts[href] for href in (row["assets"][:n * len(p.META.LAYERS)]
                                                   if year == 2025 else row["assets"])]
            if any(r is None or datetime.fromisoformat(r["modified_utc"]) >= cutoff for r in headers):
                row["status"] = "needs_original_archive"
            elif year == 2025 and any(name not in original for name in row["items"][n:]):
                row["status"] = "late_original_unverified"
            else:
                row["status"] = "timing_ready"
        counts[str(year)] = dict(Counter(row["status"] for row in rows.values()))
    freeze(folder / "timing.json", {"plans": {str(year): rows for year, rows in plans.items()},
                                  "counts": counts, "registration": p.digest(OUT / "registration.json")})
    print(counts, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("register", "target-timing", "source-timing"))
    stage = cli.parse_args().stage
    source, target = register()
    if stage == "target-timing":
        timing(target, (2025,), OUT / "target")
    if stage == "source-timing":
        timing(source, p.SRC_YEARS, OUT / "source")
