"""Checkpointed re-acquisition of the original CropNet panel, with early metadata exit."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path

from . import cropnet_pilot as base
from .pilot import write_private_json

ROOT=base.ROOT.with_name("cropnet-v1-recovery")
PLAN=base.PLAN.with_name("CROPNET_ACQUISITION_RECOVERY.md")


class SessionH5(base.RemoteH5):
    """Keep HTTPS connections alive while retaining the signed range limits."""
    def __init__(self,path,size,session):
        super().__init__(path,size)
        self.session=session

    def block(self,start):
        end=min(start+self.blocks_size,self.size)-1
        length=end-start+1
        if self.reserved+length>16*base.MIB:
            raise OSError("HDF5 range budget reached")
        self.reserved+=length
        headers={"Range":f"bytes={start}-{end}","Accept-Encoding":"identity"}
        with self.session.get(base.BASE+base.quote(self.path),headers=headers,
                              timeout=(15,22),stream=True) as response:
            if (response.status_code!=206 or response.headers.get("Content-Range")!=
                    f"bytes {start}-{end}/{self.size}"):
                raise OSError("invalid ranged response for HDF5")
            data=response.raw.read(length+1)
        if len(data)!=length:
            raise OSError("HDF5 range bytes changed")
        self.receipt[f"{start}-{end}"]=base.digest(data)
        return data


def local_csv(path,size,cap):
    name=path.rsplit("/",1)[-1]
    target=ROOT/"csv"/name
    receipt=ROOT/"csv"/(name+".receipt.json")
    if target.exists() and receipt.exists():
        expected=json.loads(receipt.read_text())
        body=target.read_bytes()
        if expected!={"path":path,"sha256":base.digest(body),"bytes":size} or len(body)!=size:
            raise ValueError("CropNet CSV cache changed")
        return body
    raw=base.download(path,size,cap)
    temp=target.with_suffix(".part")
    temp.write_bytes(raw)
    temp.replace(target)
    write_private_json(receipt,{"path":path,"bytes":size,"sha256":base.digest(raw)})
    print("Verified one registered CSV:",name,flush=True)
    return raw


def fast_panel(spec,labels):
    import h5py
    import numpy as np
    import requests

    state,year=spec["state"],spec["year"]
    existing=base.ROOT/f"{state}-{year}.json"
    if existing.is_file():
        return json.loads(existing.read_text())["rows"]
    eligible={k:v for k,v in labels.items() if k.startswith(base.STATES[state])}
    files=sorted(spec["weather"].items())
    csvs=[local_csv(path,size,12*base.MIB) for path,size in files]
    conditions=base.weather_features(csvs,year,state,eligible.keys())
    times=[f"{year}-05-15",f"{year}-06-15"]
    image=spec["image"]
    result=[]
    with requests.Session() as session, SessionH5(image["path"],image["bytes"],session) as remote, h5py.File(remote,"r") as source:
        for key in sorted(conditions,key=lambda fips:base.digest(("cropnet-v1:"+fips).encode())):
            if len(result)==12:
                break
            group=source.get(key)
            if group is None or not all(d in group for d in times):
                continue
            visual=[]
            for date in times:
                data=group[date]["data"]
                if (data.ndim!=4 or data.shape[1:]!=(224,224,3) or data.dtype!=np.dtype("uint8")):
                    raise ValueError("unexpected CropNet image array schema")
                pixels=np.asarray(data[data.shape[0]//2],dtype=np.float64)/255
                visual.extend(pixels.mean(axis=(0,1)).tolist()+pixels.std(axis=(0,1)).tolist())
            result.append({"fips":key,"state":state,"year":year,"yield":eligible[key],
                           "weather":conditions[key],"visual":visual})
        receipt={"ranges":remote.receipt,"reserved":remote.reserved,"rows":len(result),
                 "weather_sha256":{p:base.digest(v) for (p,_),v in zip(files,csvs)}}
    write_private_json(ROOT/f"{state}-{year}.json",{"receipt":receipt,"rows":result})
    print("Completed",state,year,len(result),"county-years;",receipt["reserved"],"reserved raster bytes",flush=True)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step",choices=("register","run"))
    parsed=parser.parse_args()
    old=(base.ROOT/"registration.json").read_bytes()
    contract={"source_sha256":base.digest(old),"code_sha256":base.digest(Path(__file__).read_bytes()),
              "protocol_sha256":base.digest(PLAN.read_bytes()),"base_sha256":base.digest(Path(base.__file__).read_bytes())}
    if parsed.step=="register":
        ROOT.mkdir()
        write_private_json(ROOT/"registration.json",contract)
        return
    if json.loads((ROOT/"registration.json").read_text())!=contract:
        raise ValueError("recovery contract changed")
    with (ROOT/"started").open("x") as marker:
        marker.write("one checkpointed pass\n")
    (ROOT/"csv").mkdir(exist_ok=True)
    saved=json.loads(old)
    if saved["code_sha256"]!=contract["base_sha256"]:
        raise ValueError("original pipeline changed")
    labels={}
    for year in base.YEARS:
        entry=saved["labels"][str(year)]
        labels[year]=base.parse_labels(local_csv(entry["path"],entry["bytes"],base.MIB),year)
    with ThreadPoolExecutor(max_workers=2) as workers:
        pending={workers.submit(fast_panel,s,labels[s["year"]]):s for s in saved["panels"]}
        panel=[]
        failed=[]
        for future in as_completed(pending):
            spec=pending[future]
            try:
                panel.extend(future.result())
            except (OSError,ValueError,KeyError) as exc:
                failed.append({"state":spec["state"],"year":spec["year"],"reason":type(exc).__name__,
                               "message":str(exc)})
                print("Panel stopped:",spec["state"],spec["year"],type(exc).__name__,flush=True)
    results={"failures":failed,**base.analyze(panel)}
    write_private_json(ROOT/"summary.json",results)
    print(json.dumps(results,sort_keys=True),flush=True)


if __name__=="__main__":
    main()
