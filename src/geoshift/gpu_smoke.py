"""Tiny local RTX software smoke; no model checkpoints or performance claims."""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time

from .pilot import PRIVATE, read_private_json, write_private_json

MIN_FREE=2048
MAX_TEMP_START=75
MAX_TEMP_RUNNING=82
MAX_SECONDS=50


def sensor():
    row=subprocess.check_output(["nvidia-smi","--query-gpu=name,temperature.gpu,memory.free",
        "--format=csv,noheader,nounits"],text=True,timeout=6).strip()
    values=row.split(",")
    if len(values)!=3 or "RTX 3050" not in values[0]:
        raise RuntimeError("Expected one RTX 3050 with readable NVIDIA telemetry")
    readings=float(values[1]),float(values[2])
    if not all(math.isfinite(x) and x>=0 for x in readings):
        raise RuntimeError("Invalid NVIDIA telemetry")
    return readings


def worker(kind):
    import numpy as np
    from catboost import CatBoostRegressor
    if kind=="synthetic":
        rng=np.random.default_rng(1729)
        images=rng.random((32,4,64,64),dtype=np.float32)
        x=np.concatenate([images.mean((2,3)),images.std((2,3))],axis=1)
        y=np.linspace(11,13,len(x))
    elif kind=="real-tabular":
        from .benchmark import tabular
        rows=read_private_json("sales.json")
        # First development cohort only; finite in-sample engineering check.
        rows=[r for r in rows if r["market"]=="Nantes"][:32]
        if len(rows)<16 or any(r["role"]!="development" for r in rows):
            raise RuntimeError("need at least 16 verified real development sales")
        x=np.asarray([tabular(r) for r in rows],dtype=np.float32)
        y=np.log([r["price_eur"] for r in rows])
    else:
        from .benchmark import verify_image_export
        rows=read_private_json("sales-with-images.json")
        verify_image_export(rows, read_private_json("sales.json"), read_private_json("chip-manifest.json"))
        rows=[r for r in rows if r["image_status"] == "accepted"]
        if len(rows)<4 or len({r["market"] for r in rows})<2:
            raise RuntimeError("need four authentic accepted chips across at least two development communes")
        rows=rows[:32]
        for r in rows:
            with np.load(PRIVATE/"chips"/(r["chip_key"]+".npz")) as z:
                if z["reflectance"].shape!=(4,64,64) or not bool(z["clear"].any()):
                    raise RuntimeError("invalid saved real image chip")
        x=np.asarray([r["image_features"] for r in rows],dtype=np.float32)
        y=np.log([r["price_eur"] for r in rows])
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise RuntimeError("nonfinite smoke inputs")
    model=CatBoostRegressor(iterations=3,depth=2,verbose=False,task_type="GPU",devices="0",
        allow_writing_files=False,thread_count=2,gpu_ram_part=.12,random_seed=1729)
    model.fit(x,y)
    out=model.predict(x)
    if len(out)!=len(y) or not np.isfinite(out).all():
        raise RuntimeError("GPU smoke predictions were nonfinite or wrong length")
    print(json.dumps({"samples":len(y),"finite_predictions":True,"gpu_backend":"CatBoost CUDA","iterations":3}))


def run(kind):
    t0,free0=sensor()
    if free0<MIN_FREE or t0>MAX_TEMP_START:
        raise RuntimeError("insufficient free VRAM or high temperature before smoke")
    me=[sys.executable,"-m","geoshift.gpu_smoke","--worker",kind]
    start=time.monotonic()
    peaks=[t0]
    free=[free0]
    p=subprocess.Popen(me,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        while p.poll() is None:
            if time.monotonic()-start>MAX_SECONDS:
                raise RuntimeError("GPU smoke exceeded wall-clock budget")
            t,m=sensor()
            peaks.append(t); free.append(m)
            if t>=MAX_TEMP_RUNNING:
                raise RuntimeError("GPU smoke reached thermal stop line")
            time.sleep(.25)
        out,err=p.communicate(timeout=3)
        if p.returncode:
            # Share exact backend errors for diagnostics only; data values never logged.
            raise RuntimeError("local GPU smoke failed: "+err.strip().splitlines()[-1][:240])
    finally:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill(); p.wait(timeout=3)
    d=json.loads(out.strip().splitlines()[-1])
    d.update({"status":"engineering_only","input_kind":kind,"wall_s":round(time.monotonic()-start,2),
        "peak_observed_device_temp_c":max(peaks),"minimum_observed_device_free_mib":min(free),
        "telemetry_scope":"sampled device-wide free memory; not process peak and not isolated training benchmark",
        "training_scope":"fit and finite in-sample predictions only, no held-out evaluation"})
    write_private_json(PRIVATE/("gpu-smoke-"+kind+".json"),d)
    print(d)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--worker",action="store_true")
    p.add_argument("kind",choices=("synthetic","real","real-tabular"))
    a=p.parse_args()
    worker(a.kind) if a.worker else run(a.kind)
