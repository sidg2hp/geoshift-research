"""Stage the registered development-only NASS county-grain outcomes locally."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from urllib.request import Request, urlopen

from .modis_fusion_development import DEV, digest
from .modis_panel_preflight import OUT as PREFLIGHT, STATES
from .modis_pixel_recovery import OUT as PIXELS
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-development-labels-v1"
AUDIT = PRIVATE.parent / "usda-label-source-audit"
PLAN = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_DEVELOPMENT_LABEL_SOURCE.md"
REVISION = "9aac7d9d76921af42d94a828d3460da9c0a12a07"
BASE = f"https://cdn.jsdelivr.net/gh/ProductOfAmerica/usda-county-yields@{REVISION}/data"
CAP = 128 * 1024
RELEASE = {2022: "2023-02-24T23:59:59+00:00", 2023: "2024-02-23T23:59:59+00:00",
           2024: "2025-05-06T23:59:59+00:00"}


def select(document, key):
    if (document["schema_version"] != 3 or document["state"]["fips"] != key[:2]
            or document["county"]["code"] != key[2:] or document["state"]["alpha"] != STATES[key[:2]]
            or document["commodity"] != {"slug": "corn", "desc": "CORN"}):
        raise ValueError("yield object identity disagrees with registered county")
    series = [arm for arm in document["series"] if arm["statistic"] == "YIELD" and arm.get("canonical")]
    if len(series) != 1:
        raise ValueError("expected exactly one grain yield series")
    record = series[0]
    checks = {"class": "ALL CLASSES", "prodn_practice": "ALL PRODUCTION PRACTICES",
              "util_practice": "GRAIN", "unit": "BU / ACRE"}
    if any(record[field] != value for field, value in checks.items()):
        raise ValueError("unexpected crop or yield convention")
    outcomes = {}
    for year in RELEASE:
        raw_key = str(year)
        name = f"{year}:{key}"
        if raw_key in record["suppressed"]:
            if raw_key in record["values"]:
                raise ValueError("yield both supplied and suppressed")
            outcomes[name] = {"status": "suppressed", "code": record["suppressed"][raw_key]}
        elif raw_key in record["values"]:
            value = record["values"][raw_key]
            if not math.isfinite(value) or not 0 < value <= 500:
                raise ValueError("invalid county grain yield")
            outcomes[name] = {"status": "observed", "yield": value, "first_release": RELEASE[year],
                              "year": year, "fips": key, "unit": "BU / ACRE",
                              "source": "USDA NASS SURVEY CORN GRAIN TOTAL"}
        elif raw_key in record["raw"]:
            raise ValueError("unparsed raw yield token")
    return outcomes


def acquire(key, header):
    href = f"{BASE}/states/{key[:2]}/counties/{key[2:]}/corn.json"
    if STATES[key[:2]] not in DEV or header["url"] != href or not header["etag"]:
        raise ValueError("attempt to access an unregistered outcome")
    path, receipt = OUT / f"{key}.json", OUT / f"{key}.receipt.json"
    if receipt.exists():
        saved = json.loads(receipt.read_text())
        if saved["sha256"] != digest(path) or saved["url"] != href or saved["etag"] != header["etag"]:
            raise ValueError("development label cache changed")
    else:
        with urlopen(Request(href), timeout=20) as response:
            if response.geturl() != href or response.status != 200 or response.headers["ETag"] != header["etag"]:
                raise ValueError("registered development label artifact changed")
            data = response.read(CAP + 1)
        if not 0 < len(data) <= CAP:
            raise ValueError("development yield object exceeded registered cap")
        select(json.loads(data), key)
        path.write_bytes(data)
        write_private_json(receipt, {"url": href, "etag": header["etag"], "sha256": digest(path), "bytes": len(data)})
    return select(json.loads(path.read_text()), key)


def main():
    pixel_summary = PIXELS / "summary.json"
    summary = json.loads(pixel_summary.read_text())
    passed_states = set(summary["states"])
    qualified_tiles = set()
    for year in RELEASE:
        season = json.loads((PIXELS / f"{year}.json").read_text())["results"]
        for key, row in season.items():
            if STATES[key[:2]] in passed_states and row["status"] == "eligible":
                qualified_tiles.update(row["support"]["tiles"])
    if not summary["gate"] or len(qualified_tiles) < 5:
        raise ValueError("development outcome staging requires a qualified pixel panel")
    preflight = PREFLIGHT / "registration.json"
    roster = json.loads(preflight.read_text())["counties"]
    keys = [key for key in roster if STATES[key[:2]] in DEV]
    audited = json.loads((AUDIT / "development-heads.json").read_text())
    headers = {entry["fips"]: entry for entry in audited["objects"]}
    if set(headers) != set(keys) or len(keys) != 24 or audited["revision"] != REVISION:
        raise ValueError("label source manifest does not match the frozen development roster")
    contract = {"code": digest(Path(__file__)), "protocol": digest(PLAN), "preflight": digest(preflight),
                "pixel_gate": digest(pixel_summary), "headers": digest(AUDIT / "development-heads.json"),
                "index": digest(AUDIT / "index.json"), "mirror_parser": digest(AUDIT / "refresh.py"),
                "release": RELEASE, "county_keys": keys, "revision": REVISION}
    registration = OUT / "registration.json"
    normalized = json.loads(json.dumps(contract))
    if not registration.exists():
        write_private_json(registration, normalized)
    if json.loads(registration.read_text()) != normalized:
        raise ValueError("development outcome source registration changed")
    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = {name: entry for result in pool.map(lambda k: acquire(k, headers[k]), keys)
                    for name, entry in result.items()}
    counts = Counter((key[:4], STATES[key[5:7]], outcome["status"]) for key, outcome in outcomes.items())
    report = {":".join(key): n for key, n in sorted(counts.items())}
    write_private_json(OUT / "outcomes.json", {"outcomes": outcomes, "count": report, "registration": digest(registration),
                       "staged_at": datetime.now(timezone.utc).isoformat()})
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
