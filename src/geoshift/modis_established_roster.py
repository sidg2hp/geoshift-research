"""Freeze fresh dated-crop development counties using pre-period corn production."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile

from .cropnet_pilot import REV, catalog, download, rows
from .modis_county_support import CENSUS, OUT as PRIOR
from .modis_fusion_development import DEV
from .modis_panel_preflight import OUT as TIMING, STATES, SUN
from .pilot import PRIVATE, write_private_json

OUT = PRIVATE / "modis-established-roster-v2"
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/DATED_CROP_ESTABLISHED_PRODUCTION_ROSTER.md"
HISTORY = (2017, 2018, 2019)
MIN_PRODUCTION = 1_000_000
CAP = 200_000


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def history(year):
    folder = f"USDA Crop Dataset/Corn/{year}"
    name = f"{folder}/USDA_Corn_County_{year}.csv"
    path = OUT / f"{year}.csv"
    record = OUT / f"{year}.json"
    if record.exists():
        saved = json.loads(record.read_text())
        if (saved["source"] != name or saved["revision"] != REV or digest(path) != saved["sha256"]
                or path.stat().st_size != saved["bytes"]):
            raise ValueError("historical production snapshot changed")
        body = path.read_bytes()
    else:
        size = catalog(folder)[name]
        body = download(name, size, CAP)
        path.write_bytes(body)
        saved = {"source": name, "revision": REV, "bytes": size, "sha256": digest(path)}
        write_private_json(record, saved)
    counts = {}
    for row in rows(body):
        if (row["year"], row["commodity_desc"], row["reference_period_desc"], row["domain_desc"],
            row["source_desc"], row["agg_level_desc"]) != (str(year), "CORN", "YEAR", "TOTAL", "SURVEY", "COUNTY"):
            continue
        if not row["state_ansi"].isdigit() or not row["county_ansi"].isdigit():
            continue
        key = row["state_ansi"].zfill(2) + row["county_ansi"].zfill(3)
        if STATES.get(key[:2]) not in DEV:
            continue
        value = row["PRODUCTION, MEASURED IN BU"].replace(",", "").strip()
        try:
            produced = float(value)
        except ValueError:
            continue
        if not math.isfinite(produced) or produced < 0 or key in counts:
            raise ValueError("ambiguous prior county production value")
        counts[key] = produced >= MIN_PRODUCTION
    return counts


def select(candidates):
    import shapefile
    from rasterio.warp import transform
    from shapely.geometry import shape
    from shapely.ops import transform as project

    by_state = defaultdict(list)
    with ZipFile(CENSUS) as archive:
        names = {name.rsplit(".", 1)[-1]: name for name in archive.namelist()}
        files = {key: io.BytesIO(archive.read(names[key])) for key in ("shp", "dbf", "shx")}
        with shapefile.Reader(**files, encoding="utf-8") as source:
            for index, record in enumerate(source.iterRecords()):
                key = record["GEOID"]
                if key not in candidates:
                    continue
                if key != record["STATEFP"] + record["COUNTYFP"]:
                    raise ValueError("Census county identity mismatch")
                by_state[STATES[key[:2]]].append((key, index))
            selected = {}
            for state in sorted(DEV):
                ordered = sorted(by_state[state], key=lambda row: sha256(
                    f"geoshift-modis-established-production-v2:{row[0]}".encode()).hexdigest())
                points, accepted = [], []
                if len({key for key, _ in ordered}) != len(ordered):
                    raise ValueError("duplicate Census county")
                for key, index in ordered:
                    boundary = shape(source.shape(index).__geo_interface__)
                    interior = project(lambda x, y: transform("EPSG:4269", SUN, x, y), boundary).buffer(-1000)
                    if interior.is_empty or not interior.is_valid:
                        raise ValueError("invalid county support")
                    rep = interior.representative_point()
                    if any(rep.distance(previous) < 45_000 for previous in points):
                        continue
                    accepted.append(key)
                    points.append(rep)
                    if len(accepted) == 18:
                        break
                selected[state] = {"eligible_counties": len(ordered), "selected": accepted}
    return selected


def main():
    older = [place / "registration.json" for place in (PRIOR, TIMING)]
    excluded = set().union(*(json.loads(path.read_text())["counties"] for path in older))
    contract = {"protocol": digest(PROTOCOL), "code": digest(Path(__file__)), "census": digest(CENSUS),
                "prior_rosters": {p.parent.name: digest(p) for p in older}, "history": list(HISTORY), "revision": REV}
    registration = OUT / "registration.json"
    if not registration.exists():
        write_private_json(registration, contract)
    if json.loads(registration.read_text()) != contract:
        raise ValueError("established production design changed")
    with ThreadPoolExecutor(max_workers=3) as pool:
        past = list(pool.map(history, HISTORY))
    marks = Counter(key for snapshot in past for key, qualifies in snapshot.items() if qualifies)
    eligible = {key for key, n in marks.items() if n >= 2 and key not in excluded}
    roster = select(eligible)
    count = sum(len(entry["selected"]) for entry in roster.values())
    write_private_json(OUT / "results.json", {"registration": digest(registration), "status": "frozen" if count == 72
                       else "insufficient_established_corn_counties", "by_state": roster, "county_count": count,
                       "number_excluded": len(excluded)})
    print({state: (info["eligible_counties"], len(info["selected"])) for state, info in roster.items()})


if __name__ == "__main__":
    main()
