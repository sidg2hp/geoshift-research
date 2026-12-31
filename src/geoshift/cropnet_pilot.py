"""Bounded nominal-window CropNet corn pilot with whole-state holdouts."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import calendar
import statistics
from urllib.parse import quote
from urllib.request import Request, urlopen

from .pilot import PRIVATE, write_private_json

REV = "1dcfbe99d49910bd108b27ec0ca9b2b309a2be7e"
HOST = "https://huggingface.co"
BASE = HOST + "/datasets/CropNet/CropNet/resolve/" + REV + "/"
API = HOST + "/api/datasets/CropNet/CropNet/tree/" + REV + "/"
STATES = {"IA": "19", "IL": "17", "NE": "31", "OH": "39"}
STATE_NAMES = {"IA": "IOWA", "IL": "ILLINOIS", "NE": "NEBRASKA", "OH": "OHIO"}
YEARS = (2020,2022)
MONTHS = (4,5,6)
WX = ("Avg Temperature (K)","Precipitation (kg m**-2)","Relative Humidity (%)",
      "Downward Shortwave Radiation Flux (W m**-2)","Vapor Pressure Deficit (kPa)")
ROOT = PRIVATE / "cropnet-v1"
PLAN = Path(__file__).resolve().parents[2] / "docs/CROPNET_DEVELOPMENT_PILOT.md"
MIB = 2**20


def download(path, size, cap):
    if not 0<size<=cap:
        raise ValueError("unsafe CSV size in registered manifest")
    with urlopen(BASE+quote(path),timeout=30) as r:
        body=r.read(size+1)
    if len(body)!=size:
        raise ValueError("registered CSV size changed")
    return body


def catalog(folder):
    with urlopen(API+quote(folder),timeout=18) as r:
        response=r.read(2*MIB+1)
    if len(response)>2*MIB:
        raise ValueError("CropNet tree exceeded metadata cap")
    return {v["path"]:v["size"] for v in json.loads(response) if v["type"]=="file"}


def digest(value):
    return hashlib.sha256(value).hexdigest()


def registration():
    def state_year(pair):
        state,year=pair
        fips=STATES[state]
        w=f"WRF-HRRR Computed Dataset/data/{year}/{state}"
        a=f"Sentinel-2 Imagery/data/NDVI/{year}/{state}"
        weather=catalog(w)
        image=catalog(a)
        paths=[f"{w}/HRRR_{fips}_{state}_{year}-{m:02}.csv" for m in MONTHS]
        shard=f"{a}/Vegetation_{fips}_{state}_{year}-04-01_{year}-06-30.h5"
        return {"state":state,"year":year,"weather":{p:weather[p] for p in paths},
                "image":{"path":shard,"bytes":image[shard]}}

    with ThreadPoolExecutor(max_workers=2) as pool:
        panels=list(pool.map(state_year,((s,y) for s in STATES for y in YEARS)))
    labels={}
    for y in YEARS:
        folder=f"USDA Crop Dataset/Corn/{y}"
        path=f"{folder}/USDA_Corn_County_{y}.csv"
        labels[str(y)]={"path":path,"bytes":catalog(folder)[path]}
    return {"revision":REV,"code_sha256":digest(Path(__file__).read_bytes()),
            "protocol_sha256":digest(PLAN.read_bytes()),"panels":panels,"labels":labels}


class RemoteH5(io.RawIOBase):
    """Seekable byte-exact publicly hosted HDF5 with a per-shard budget."""
    blocks_size=65536

    def __init__(self,path,size):
        self.path,self.size=path,size
        self.pos=0
        self.blocks={}
        self.receipt={}
        self.reserved=0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self,pos,whence=0):
        self.pos=(0,self.pos,self.size)[whence]+pos
        if self.pos<0:
            raise OSError("attempt to seek before HDF5 start")
        return self.pos

    def block(self,start):
        end=min(start+self.blocks_size,self.size)-1
        length=end-start+1
        if self.reserved+length>16*MIB:
            raise OSError("HDF5 range budget reached")
        self.reserved+=length
        request=Request(BASE+quote(self.path),headers={"Range":f"bytes={start}-{end}"})
        with urlopen(request,timeout=20) as r:
            if (r.status!=206 or r.headers["Content-Range"]!=f"bytes {start}-{end}/{self.size}"):
                raise OSError("invalid ranged response for HDF5")
            result=r.read(length+1)
        if len(result)!=length:
            raise OSError("HDF5 range bytes changed")
        self.receipt[f"{start}-{end}"]=digest(result)
        return result

    def readinto(self,buffer):
        count=0
        while count<len(buffer) and self.pos<self.size:
            start=self.pos//self.blocks_size*self.blocks_size
            if start not in self.blocks:
                self.blocks[start]=self.block(start)
            offset=self.pos-start
            chunk=self.blocks[start][offset:offset+len(buffer)-count]
            buffer[count:count+len(chunk)]=chunk
            count+=len(chunk)
            self.pos+=len(chunk)
        return count


def rows(body):
    return csv.DictReader(io.StringIO(body.decode("utf-8-sig")))


def parse_labels(body,year):
    result={}
    for r in rows(body):
        if (r["commodity_desc"],r["reference_period_desc"],r["agg_level_desc"],
            r["domain_desc"],r["year"]) != ("CORN","YEAR","COUNTY","TOTAL",str(year)):
            continue
        if not r["state_ansi"].isdigit() or not r["county_ansi"].isdigit():
            continue
        key=r["state_ansi"].zfill(2)+r["county_ansi"].zfill(3)
        if key[:2] not in STATES.values():
            continue
        try:
            value=float(r["YIELD, MEASURED IN BU / ACRE"].replace(",",""))
        except ValueError:
            continue
        if math.isfinite(value) and value>0:
            if key in result:
                raise ValueError("duplicate eligible USDA county-year")
            result[key]=value
    return result


def weather_features(bodies,year,state,allowed):
    slots=defaultdict(dict)
    for month,body in zip(MONTHS,bodies):
        for r in rows(body):
            if r["Daily/Monthly"]!="Daily" or r["FIPS Code"].zfill(5) not in allowed:
                continue
            if (int(r["Year"]),int(r["Month"]),r["State"])!=(year,month,STATE_NAMES[state]):
                raise ValueError("weather row outside its declared input window")
            key=r["FIPS Code"].zfill(5)
            day_value=float(r["Day"])
            if not day_value.is_integer() or not 1<=day_value<=calendar.monthrange(year,month)[1]:
                raise ValueError("invalid weather date")
            day=int(day_value)
            grid=r["Grid Index"]
            values=[float(r[k]) for k in WX]
            xy=[(float(r[f"{a} (llcrnr)"])+float(r[f"{a} (urcrnr)"]))/2 for a in ("Lat","Lon")]
            group=slots[key,month,day]
            if grid in group or not all(math.isfinite(v) for v in (*values,*xy)):
                raise ValueError("duplicate or nonfinite daily weather grid")
            group[grid]=values+xy
    output={}
    for key in allowed:
        samples=[]
        features=[]
        for month in MONTHS:
            daily=[]
            for day in range(1,calendar.monthrange(year,month)[1]+1):
                coordinates=slots.get((key,month,day))
                if not coordinates:
                    break
                daily.append([statistics.mean(s) for s in zip(*coordinates.values())])
            if len(daily)!=calendar.monthrange(year,month)[1]:
                break
            for values in list(zip(*daily))[:len(WX)]:
                features.extend((statistics.mean(values),statistics.pstdev(values)))
            samples.extend(daily)
        if len(features)==2*len(WX)*len(MONTHS):
            lat=statistics.mean(d[-2] for d in samples)
            lon=statistics.mean(d[-1] for d in samples)
            output[key]=features+[lat,lon,year]
    return output


def build_panel(spec, labels):
    import h5py
    import numpy as np

    state,year=spec["state"],spec["year"]
    eligible={k:v for k,v in labels.items() if k.startswith(STATES[state])}
    csvs=[download(p,size,12*MIB) for p,size in sorted(spec["weather"].items())]
    weather=weather_features(csvs,year,state,eligible.keys())
    image = spec["image"]
    kept=[]
    with RemoteH5(image["path"],image["bytes"]) as file,h5py.File(file,"r") as source:
        times=[f"{year}-05-15",f"{year}-06-15"]
        choices=[key for key in weather if key in source and all(d in source[key] for d in times)]
        selected=sorted(choices,key=lambda x:digest(("cropnet-v1:"+x).encode()))[:12]
        for key in selected:
            visual=[]
            for day in times:
                data=source[key][day]["data"]
                if data.ndim!=4 or data.shape[1:]!=(224,224,3) or data.dtype!=np.dtype("uint8"):
                    raise ValueError("unexpected CropNet image array schema")
                pixels=np.asarray(data[data.shape[0]//2],dtype=np.float64)/255
                visual.extend(pixels.mean(axis=(0,1)).tolist()+pixels.std(axis=(0,1)).tolist())
            kept.append({"fips":key,"state":state,"year":year,"yield":eligible[key],
                         "weather":weather[key],"visual":visual})
        receipt={"ranges":file.receipt,"reserved":file.reserved,
                 "weather_sha256":{p:digest(v) for p,v in zip(sorted(spec["weather"]),csvs)},
                 "state":state,"year":year,"rows":len(kept)}
    write_private_json(ROOT/f"{state}-{year}.json",{"receipt":receipt,"rows":kept})
    print(state,year,len(kept),"complete county-years;",receipt["reserved"],"reserved visual bytes",flush=True)
    return kept


def analyze(panel):
    from catboost import CatBoostRegressor

    if len({(r["fips"],r["year"]) for r in panel})!=len(panel):
        raise ValueError("duplicate county-year")
    control={}
    for state in STATES:
        for year in YEARS:
            group=sorted((r for r in panel if (r["state"],r["year"])==(state,year)),
                         key=lambda r:(r["weather"][-2],r["weather"][-3],r["fips"]))
            if len(group)<8:
                return {"status":"insufficient_eligible_state_year", "state":state,"year":year}
            for row,donor in zip(group,group[1:]+group[:1]):
                control[row["fips"],year]=donor["visual"]

    outcomes={}
    for state in STATES:
        train=[r for r in panel if r["state"]!=state]
        test=[r for r in panel if r["state"]==state]
        if set(r["fips"] for r in train)&set(r["fips"] for r in test):
            raise ValueError("state fold crosses county identities")
        outcomes[state]={}
        for name,features in (
            ("anchor",lambda r:r["weather"]),
            ("fused",lambda r:r["weather"]+r["visual"]),
            ("shuffled",lambda r:r["weather"]+control[r["fips"],r["year"]]),
        ):
            model=CatBoostRegressor(iterations=120,depth=3,learning_rate=.05,loss_function="MAE",
                                    random_seed=1729,thread_count=2,verbose=False,allow_writing_files=False)
            model.fit([features(r) for r in train],[r["yield"] for r in train])
            prediction=model.predict([features(r) for r in test])
            outcomes[state][name]=statistics.mean(abs(float(p)-r["yield"]) for r,p in zip(test,prediction))
    return {"status":"nominal_window_exploratory","by_state":outcomes,"rows":len(panel),
            "macro":{k:statistics.mean(v[k] for v in outcomes.values()) for k in ("anchor","fused","shuffled")}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("register","run"))
    args=parser.parse_args()
    if args.mode=="register":
        sealed=registration()
        ROOT.mkdir()
        write_private_json(ROOT/"registration.json",sealed)
        print("Registered 8 state-years at pinned CropNet revision.",flush=True)
    else:
        saved=json.loads((ROOT/"registration.json").read_text())
        if (saved["revision"]!=REV or saved["code_sha256"]!=digest(Path(__file__).read_bytes())
                or saved["protocol_sha256"]!=digest(PLAN.read_bytes())):
            raise ValueError("CropNet registration changed")
        with (ROOT/"started").open("x") as marker:
            marker.write("one bounded exploratory pass\n")
        labels={}
        hashes={}
        for year in YEARS:
            entry=saved["labels"][str(year)]
            blob=download(entry["path"],entry["bytes"],MIB)
            hashes[str(year)]=digest(blob)
            labels[year]=parse_labels(blob,year)
        write_private_json(ROOT/"label-receipts.json",hashes)
        with ThreadPoolExecutor(max_workers=2) as workers:
            futures=[workers.submit(build_panel,s,labels[s["year"]]) for s in saved["panels"]]
            panel=[r for f in futures for r in f.result()]
        out=analyze(panel)
        write_private_json(ROOT/"summary.json",out)
        print(json.dumps(out,sort_keys=True),flush=True)


if __name__=="__main__":
    main()
