"""Independent NASS history screen. No target imagery or outcome endpoints."""
import csv
import io
import re
import tempfile
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from statistics import median
from urllib.request import Request, urlopen
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from . import modis_independent_qualification as prior
from . import modis_pivot_replication as p

OUT = p.OUT / "nass-geography-v1"
META = OUT / "metadata"
PLAN = p.ROOT / "docs/PIVOT_NASS_GEOGRAPHY_PREREGISTRATION.md"
MEMBER = "cybench-data/maize/US/yield_maize_US.csv"
URL = "https://zenodo.org/records/15008945/files/cybench-data.zip?download=1"
SIZE = 5739369132
START, END = 4714516899, 4715296715
YEARS = {"2017", "2018", "2019", "2020"}


def register():
    states, source = prior.verify()
    stop = prior.OUT / "qualification-lock.json"
    if prior.digest(stop) != "58a6e9c4b1f9958d1dfb10cf9e0ade24e3b59ee0e6fd462627892cf5d0875845":
        raise ValueError("prior result changed")
    paths = [PLAN, stop, prior.OUT / "registration.json", Path(__file__), Path(p.__file__),
             Path(prior.__file__), Path(p.inputs.__file__), *sorted(META.iterdir())]
    record = p.read(META / "release.json")
    file, = [x for x in record["files"] if x["key"] == "cybench-data.zip"]
    if (file["size"] != SIZE or record["metadata"]["doi"] != "10.5281/zenodo.15008945"
            or record["metadata"]["publication_date"] != "2025-03-11"):
        raise ValueError("release mismatch")
    path = OUT / "registration.json"
    now = p.read(path)["frozen_at_ist"] if path.exists() else datetime.now(ZoneInfo("Asia/Kolkata")).isoformat()
    lock = dict(frozen_at_ist=now, candidates=states, source_keys=sorted(source),
                reserve=sorted(p.RESERVED), history_years=sorted(YEARS), url=URL,
                member=MEMBER, crc=3183028307, size=3213699, byte_range=[START, END],
                files={str(f.relative_to(p.ROOT)):prior.digest(f) for f in paths})
    p.freeze(path, lock)
    return states, source, prior.digest(path)


def history(lines, states, source):
    if set(states) & (p.RESERVED | set(p.SOURCE_STATES)) or any(k[:2] not in p.SOURCE_STATES for k in source):
        raise ValueError("geographic overlap")
    rows = csv.reader(lines)
    names = next(rows)
    cols = ["adm_id", "harvest_year", "yield"]
    if any(names.count(c) != 1 for c in cols):
        raise ValueError("invalid schema")
    loc, year, value = map(names.index, cols)
    seen, records = set(), defaultdict(dict)
    for row in rows:
        if row[year] not in YEARS:
            continue
        match = re.fullmatch(r"US-(\d{2})-(\d{3})",row[loc])
        if not match:
            raise ValueError("unexpected US county identifier format")
        code, county = match.groups()
        key = code+county
        if code in p.RESERVED or (code not in states and key not in source):
            continue
        if (key,row[year]) in seen:
            raise ValueError("duplicate county year")
        seen.add((key,row[year]))
        token = row[value].strip()
        if token in {"","NA","NaN","(D)","(Z)","(NA)","(X)"}:
            continue
        number = Decimal(token)
        if not number.is_finite() or number <= 0:
            raise ValueError("invalid archived yield")
        records[key][row[year]] = float(round(number / Decimal("0.0628"), 9))
    return {k: v for k,v in records.items() if len(v) >= 3}


def load(states, source):
    directory = (META / "directory.bin").read_bytes()
    with tempfile.TemporaryFile() as sparse:
        sparse.seek(SIZE-len(directory))
        sparse.write(directory)
        with ZipFile(sparse) as archive:
            info = archive.getinfo(MEMBER)
            if (info.header_offset, info.file_size, info.CRC) != (START,3213699,3183028307):
                raise ValueError("member identity mismatch")
            req = Request(URL, headers={"Range":f"bytes={START}-{END}","Accept-Encoding":"identity"})
            with urlopen(req,timeout=90) as response:
                if response.status != 206 or response.headers["Content-Range"] != f"bytes {START}-{END}/{SIZE}":
                    raise ValueError("Zenodo range not confirmed")
                chunk = response.read(END-START+2)
            if len(chunk) != END-START+1:
                raise ValueError("short reply")
            sparse.seek(START)
            sparse.write(chunk)
            sparse.flush()
            with archive.open(info) as raw:
                records = history(io.TextIOWrapper(raw,encoding="utf-8-sig"), states, source)
    return records, sha256(chunk).hexdigest()


def select(points, levels, state):
    order = sorted(points, key=lambda k: sha256(
        f"geoshift-modis-established-production-v2:{k}".encode()).hexdigest())
    keys = []
    for key in order:
        if all(points[key].distance(points[other]) >= 45000 for other in keys):
            keys.append(key)
            if len(keys) == 18:
                break
    capacity = len(p.pair_assignments([
        dict(state=state, year=2025, id=k, point=points[k], history=levels[k], quality=0.)
        for k in keys]))
    return keys, capacity


def screen(states, levels):
    import shapefile
    targets = {k for k in levels if k[:2] in states}
    if any(k[:2] in p.RESERVED for k in levels):
        raise ValueError("reserve overlap")
    with ZipFile(p.META.CENSUS) as z:
        member, = [f for f in z.namelist() if f.endswith(".dbf")]
        with shapefile.Reader(dbf=io.BytesIO(z.read(member))) as db:
            valid = {r["GEOID"] for r in db.iterRecords() if r["STATEFP"] in states}
    _, geo = p.inputs.boundaries(targets & valid)
    counts, chosen = {}, []
    for code, state in states.items():
        points = {k: g.representative_point() for k,g in geo.items() if k[:2] == code}
        keys, capacity = select(points, levels, state)
        keep = len(keys) >= 8 and capacity >= 3
        counts[state] = dict(history=sum(k.startswith(code) for k in targets),
                             geometries=len(points), selected=len(keys), potential=capacity, keep=keep)
        if keep:
            chosen.extend(keys)
    retained = [r for r in counts.values() if r["keep"]]
    potential = sum(r["potential"] for r in retained)
    return dict(states=counts, qualifying_states=len(retained), potential=potential,
                selected_keys=sorted(chosen), gate=len(retained) >= 6 and potential >= 30)


def run():
    states, source, reg = register()
    path = OUT / "history.json"
    if not path.exists():
        rows, sha = load(states,source)
        p.freeze(path,dict(registration=reg,range_sha256=sha,records=rows))
    saved = p.read(path)
    if saved["registration"] != reg:
        raise ValueError("history lock mismatch")
    levels = {k:median(v.values()) for k,v in saved["records"].items()}
    result = screen(states,levels)
    result.update(registration=reg,history_sha256=prior.digest(path),
                  source_with_history=len(source & levels.keys()),outcomes_opened=False)
    p.freeze(OUT / "roster-screen.json",result)
    print(result)


if __name__ == "__main__":
    run()
