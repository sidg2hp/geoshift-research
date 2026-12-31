"""Outcome-blind archive checks for the 2026 temporal replication."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from unittest.mock import patch

from . import modis_pivot_alternative_score as score
from . import modis_pivot_source_recovery as recovery

p = score.p
OUT = p.OUT / "temporal-2026-v1"
STUDY = score.qa.study
PLAN = p.ROOT / "docs/PIVOT_TEMPORAL_2026_PREREGISTRATION.md"
CUTOFF = datetime(2026, 7, 25, tzinfo=timezone.utc)


def register():
    source, target, locks = score.gate()
    rows = locks["source"]["source_training"]
    if (len(rows) < 40 or len({k[5:7] for k in rows}) < 4 or
            {k[:2] for k in target} != set(p.TARGET_STATES) or
            {k[:2] for k in source|target} & p.RESERVED):
        raise ValueError("source or geography gate failed")
    paths = [PLAN, STUDY.PLAN, recovery.PLAN, STUDY.OUT / "registration.json",
             STUDY.OUT / "source/match-lock.json", score.SCORE / "forecast-lock.json",
             p.OUT / "hrrr-weather.json", p.META.CENSUS, *p.previous.history_assets(),
             *[Path(m.__file__) for m in (p,score,STUDY,score.qa,p.pixels,p.META,
                                           p.weather,recovery,score.expert,score.mao)]]
    path = OUT / "registration.json"
    now = p.read(path)["frozen_at_ist"] if path.exists() else datetime.now(ZoneInfo("Asia/Kolkata")).isoformat()
    p.freeze(path,dict(frozen_at_ist=now,year=2026,cutoff=CUTOFF.isoformat(),
                       source=sorted(source),target=sorted(target),reserve=sorted(p.RESERVED),
                       released_matches=len(rows),days=list(STUDY.DAYS),
                       files={str(f.relative_to(p.ROOT)):p.digest(f) for f in paths}))
    print("Temporal registration",p.digest(path),len(rows),"source matches",flush=True)
    return source, target


def weather(target):
    # Isolate the recovery writer from the original discovery directory.
    with patch.object(recovery, "OUT", OUT), patch.object(p,"OUT",OUT/"export"),             patch.object(p,"SRC_YEARS",()), patch.object(p,"TEST_YEARS",(2026,)),             patch.object(p.weather,"pin",p.weather.pin):
        p.freeze(p.OUT/"registration.json",p.read(OUT/"registration.json"))
        recovery.operational_weather(set(),target)


def timing(target):
    with patch.object(STUDY,"OUT",OUT), patch.object(p.META,"OUT",p.META.OUT),             patch.object(p.META,"YEARS",p.META.YEARS), patch.object(p.META,"DOYS",p.META.DOYS):
        STUDY.timing(target,(2026,),OUT/"target")


def nasa():
    from concurrent.futures import ThreadPoolExecutor
    _, target = register()
    folder = OUT/"target"
    timing = p.read(folder/"timing.json")
    plans = timing["plans"]["2026"]
    if set(plans)!=target or timing["registration"]!=p.digest(OUT/"registration.json"):
        raise ValueError("unregistered NASA request")
    names = sorted({name for row in plans.values() if row["status"]=="needs_original_archive"
                    for name in row["items"]})
    with patch.object(recovery,"CUTOFF",CUTOFF), ThreadPoolExecutor(max_workers=4) as pool:
        catalog = dict(zip(names,pool.map(recovery.granule,names)))
    p.freeze(OUT/"cmr.json",dict(granules=catalog,timing=p.digest(folder/"timing.json")))
    for name,r in catalog.items():
        print(name,r["status"],[x['Date'] for x in r.get("provider_dates",[]) if x["Type"]=="Insert"])


def inventory():
    from collections import Counter
    from urllib.parse import urlsplit
    _, target = register()
    folder = OUT/"target"
    timing = p.read(folder/"timing.json")
    cmr = p.read(OUT/"cmr.json")
    if (cmr["timing"] != p.digest(folder/"timing.json") or
            timing["registration"] != p.digest(OUT/"registration.json")):
        raise ValueError("archive receipt mismatch")
    plans = timing["plans"]["2026"]
    expected = {name for plan in plans.values() for name in plan["items"]}
    if set(plans) != target or expected != set(cmr["granules"]) or len(expected)!=14:
        raise ValueError("unexpected tile set")
    assets = {}
    for name,r in cmr["granules"].items():
        url, = r["download_urls"]
        provider = urlsplit(url)
        dates = [datetime.fromisoformat(e["Date"]) for e in r["provider_dates"] if e["Type"]=="Insert"]
        meta, = r["data_granule"]["ArchiveAndDistributionInformation"]
        size = round(meta["Size"]*1024**2)
        if (r["status"]!="timely_insert" or len(dates)!=1 or dates[0]>=CUTOFF
                or r["meta"]["native-id"] != name or name.split(".")[1] not in ("A2026161","A2026177")
                or name.split(".")[3]!="061" or meta["SizeUnit"]!="MB" or not 0<size<=300*1024**2
                or provider.scheme!="https" or provider.netloc!="data.lpdaac.earthdatacloud.nasa.gov"
                or provider.path!=f"/lp-prod-protected/MOD13Q1.061/{name}/{name}.hdf"
                or provider.query or provider.fragment):
            raise ValueError("invalid provider or archive identity")
        assets[name] = dict(url=url, bytes=size, provider_dates=r["provider_dates"],
                            cmr_sha256=r["response_sha256"])
    wx = p.read(OUT/"hrrr-weather.json")
    if (set(wx["features"]) != {"2026:"+k for k in target} or wx["cycles"]!=16 or wx["missing"]):
        raise ValueError("incomplete weather")
    headers = [p.read(x) for x in (folder/"headers").glob("*.json")]
    if {r["href"] for r in headers}!={link for row in plans.values() for link in row["assets"]}:
        raise ValueError("mirror receipts incomplete")
    lock = dict(assets=assets,weather_rows=len(wx["features"]),cycles=wx["cycles"],
                range_bytes=wx["bytes_planned"],mirror_dates=dict(Counter(h['modified_utc'][:10] for h in headers)),
                files={str(path.relative_to(p.ROOT)):p.digest(path) for path in
                       [OUT/"registration.json",OUT/"cmr.json",OUT/"hrrr-weather.json",OUT/"hrrr-inventory.json",
                        *sorted((OUT/"hrrr-cycles").glob("*.json")), *sorted(folder.glob("*.json")),
                        *sorted((folder/"headers").glob("*.json"))]})
    p.freeze(OUT/"archive-lock.json",lock)
    return assets


def recover():
    earth = STUDY.native.earth
    assets = inventory()
    folder = OUT/"originals"
    folder.mkdir(exist_ok=True)
    with patch.object(earth,"OUT",folder):
        for name,record in assets.items():
            earth.recover(name,record)


def support(counts):
    return sum(counts.values())>=30 and sum(n>=3 for n in counts.values())>=6


def pixels():
    import sys
    from affine import Affine
    from collections import Counter
    from datetime import date
    from contextlib import ExitStack
    native = STUDY.native
    assets = inventory()
    folder = OUT/"originals"
    sys.path.insert(0,str(recovery.OUT/"hdf4-python"))
    from pyhdf.SD import SD, SDC
    plans = p.read(OUT/"target/timing.json")["plans"]["2026"]
    items = {}
    for start in (date(2026,6,10),date(2026,6,26)):
        by_tile = p.META.selected_items(p.read(OUT/f"target/catalog-{start}.json"),start)
        items.update({v[0]["id"]:v[0] for v in by_tile.values()})
    _, geo = p.inputs.boundaries(set(plans))
    data, receipts = {}, {}
    with ExitStack() as stack:
        handles = {}
        for name,record in assets.items():
            path = folder/(name+".hdf")
            receipts[name] = native.earth.validate(path,name,record)
            if receipts[name]!=p.read(folder/(name+".receipt.json")):
                raise ValueError("original object changed")
            h = SD(str(path),SDC.READ)
            stack.callback(h.end)
            native.check_hdf(h,name,Affine(*items[name]["properties"]["proj:transform"][:6]))
            handles[name]=h

        def observe(item, county, *_):
            return native.native_observations(handles[item["id"]],item,county)

        with patch.object(p.pixels,"observations",observe):
            for k,row in plans.items():
                data[k]=p.pixels.metrics(row,items,geo[k],None,None,None,None)
    p.freeze(OUT/"pixels.json",dict(archive=p.digest(OUT/"archive-lock.json"),receipts=receipts,results=data))
    history = p.previous.study.historical_levels(set(plans),p.previous.history_assets())
    rows = [dict(id="2026:"+k,year=2026,state=p.TARGET_STATES[k[:2]],point=geo[k].representative_point(),
                 history=history[k],quality=row["support"]["fraction"]) for k,row in data.items()
            if k in history and row["status"]=="eligible"]
    donors = p.pair_assignments(rows)
    counts = {s:sum(k[5:7]==c for k in donors) for c,s in p.TARGET_STATES.items()}
    gate = dict(donors=donors,states=counts,support_gate=support(counts),pixel_hash=p.digest(OUT/"pixels.json"),
                statuses=dict(Counter(r["status"] for r in data.values())))
    p.freeze(OUT/"match-lock.json",gate)
    print(gate["statuses"],counts,gate["support_gate"])



def checked_matches(gate, eligible):
    from collections import Counter
    donors = gate["donors"]
    counts = Counter(p.TARGET_STATES[k[5:7]] for k in donors)
    if (not gate["support_gate"] or not support(counts)
            or gate["states"] != {s: counts[s] for s in p.TARGET_STATES.values()}
            or set(donors) != set(donors.values()) or not donors.keys() <= eligible
            or any(k == v or k[:7] != v[:7] or not k.startswith("2026:") for k,v in donors.items())):
        raise ValueError("temporal donor gate failed")
    return donors


def predict():
    from math import isfinite
    # Recompute from original bytes and require equality with the frozen QA and donor map.
    pixels()
    source, target, locks = score.gate()
    gate = p.read(OUT / "match-lock.json")
    data = p.read(OUT / "pixels.json")["results"]
    matched = checked_matches(gate, {"2026:"+k for k,r in data.items() if r["status"] == "eligible"})
    prior = p.read(score.SCORE / "forecast-lock.json")
    if any(p.digest(p.ROOT / k) != v for k,v in prior["files"].items()):
        raise ValueError("source fitting inputs changed")
    wx, rows, training, templates, geo, inputs = score.load_features(source, target, locks)
    source_matches = set(locks["source"]["source_training"])
    order = [r["id"] for r in training]
    if sorted(order) != prior["source_rows"] or sorted(source_matches) != prior["matched_source_rows"]:
        raise ValueError("source cohort changed")
    rows = {k:r for k,r in rows.items() if k[:4] in ("2022","2023")}
    weather = {k:wx["operational"][k] for k in rows}
    weather.update(p.read(OUT / "hrrr-weather.json")["features"])
    held = []
    for template in templates:
        key = template["fips"]
        pixel = data[key]
        row = {k:template[k] for k in ("state","fips","geo","xy","level")}
        row["id"] = "2026:" + key
        row["quality"], row["image"] = (score.BASE.prior.covariates(pixel)
                                         if pixel["status"] == "eligible" else (None,None))
        held.append(row)
        rows[row["id"]] = row
    expected = {"2026:"+k for k in target}
    if len(held) != len(target) or {r["id"] for r in held} != expected or set(rows) != set(weather):
        raise ValueError("target roster mismatch")
    forecasts, inner = score.forecasts(weather, rows, training, held, {k:geo[k] for k in source},
                                       {**locks["source"]["donors"], **matched}, source_matches, set(matched))
    arms = (*score.MATCHED, "anchor", "always_fuse", "mao")
    if (set(forecasts) != expected or not inner or
            any(not isfinite(r[a]) for r in forecasts.values() for a in arms) or
            any(r["matched"] != (k in matched) or
                (k not in matched and any(r[a] != r["anchor"] for a in score.MATCHED))
                for k,r in forecasts.items())):
        raise ValueError("incomplete forecasts or fallback mismatch")
    files = [Path(__file__), Path(STUDY.native.__file__), Path(STUDY.native.earth.__file__),
             Path(p.inputs.__file__), score.SCORE / "forecast-lock.json", *inputs,
             *(OUT / (name+".json") for name in ("registration","archive-lock","pixels","match-lock"))]
    path = OUT / "forecast-lock.json"
    p.freeze(path, dict(files={str(f.relative_to(p.ROOT)):p.digest(f) for f in files},
                        source_rows=order, matched_source_rows=sorted(source_matches),
                        target_donors=matched, mao_inner_pairs=inner, predictions={"operational":forecasts}))
    print("Locked", len(forecasts), "forecasts", len(matched), "matched", p.digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    stages = {"register":register,"weather":weather,"timing":timing,"nasa":nasa,
              "inventory":inventory,"recover":recover,"pixels":pixels,"predict":predict}
    parser.add_argument("stage",choices=stages)
    stage = parser.parse_args().stage
    if stage in ("weather","timing"):
        stages[stage](register()[1])
    else:
        stages[stage]()
