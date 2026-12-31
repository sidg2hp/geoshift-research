"""Replay CropNet with a forward-year geography holdout and local image swaps."""
from collections import Counter
import json
import math
import statistics

from . import cropnet_pilot as base
from .cropnet_recovery import ROOT
from .pilot import write_private_json

N=16
SEED=1729


def available():
    registration=json.loads((base.ROOT/"registration.json").read_text())
    result=[]
    for item in registration["panels"]:
        name=f"{item['state']}-{item['year']}.json"
        path=ROOT/name
        if not path.exists():
            path=base.ROOT/name
        panel=json.loads(path.read_text())["rows"]
        if len(panel)<8:
            raise ValueError("insufficient crop panel for shift sensitivity")
        if any((r["state"],r["year"])!=(item["state"],item["year"]) for r in panel):
            raise ValueError("crop panel contradicts registration")
        result.extend(panel)
    if len({key(r) for r in result})!=len(result):
        raise ValueError("duplicate crop county-year")
    return result


def key(row):
    return row["fips"],row["year"]


def swaps(rows):
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    groups=[]
    for state in base.STATES:
        for year in base.YEARS:
            g=[r for r in rows if r["state"]==state and r["year"]==year]
            costs=np.full((len(g),len(g)),np.inf)
            for i,v in enumerate(g):
                lat,lon=v["weather"][-3:-1]
                for j,w in enumerate(g):
                    other_lat,other_lon=w["weather"][-3:-1]
                    x=(lon-other_lon)*math.cos(math.radians((lat+other_lat)/2))
                    y=lat-other_lat
                    distance=111.32*math.hypot(x,y)
                    if distance>=20:
                        costs[i,j]=distance
            groups.append((g,costs))
    rng=np.random.default_rng(SEED)
    out=[]
    for _ in range(N):
        assignment={}
        for g,costs in groups:
            left,right=linear_sum_assignment(costs+rng.uniform(0,150,costs.shape))
            assignment.update({key(g[i]):g[j]["visual"] for i,j in zip(left,right)})
        out.append(assignment)
    return out


def predictions(train,test,fn):
    from catboost import CatBoostRegressor

    model=CatBoostRegressor(iterations=120,depth=3,learning_rate=.05,loss_function="MAE",
                            random_seed=1729,thread_count=2,verbose=False,allow_writing_files=False)
    model.fit([fn(r) for r in train],[r["yield"] for r in train])
    return [float(v) for v in model.predict([fn(r) for r in test])]


def evaluate(rows,forward,controls):
    outcomes={}
    placebo=[]
    for state in base.STATES:
        train=[r for r in rows if r["state"]!=state and (not forward or r["year"]==2020)]
        test=[r for r in rows if r["state"]==state and (not forward or r["year"]==2022)]
        if set(r["fips"] for r in train)&set(r["fips"] for r in test):
            raise ValueError("crop source and score folds overlap in county")
        def losses(values):
            return [abs(r["yield"]-v) for r,v in zip(test,values)]
        anchor=losses(predictions(train,test,lambda r:r["weather"]))
        real=losses(predictions(train,test,lambda r:r["weather"]+r["visual"]))
        gains=[a-b for a,b in zip(anchor,real)]
        outcomes[state]={"n":len(test),"anchor":statistics.mean(anchor),"real":statistics.mean(real),
                         "oracle":statistics.mean(map(min,zip(anchor,real))),
                         "gains":Counter("improved" if g>0 else "worsened" if g<0 else "tie" for g in gains)}
        placebo.append([statistics.mean(losses(predictions(train,test,lambda r:r["weather"]+p[key(r)])))
                        for p in controls])
    macro={k:statistics.mean(d[k] for d in outcomes.values()) for k in ("anchor","real","oracle")}
    values=[statistics.mean(scores) for scores in zip(*placebo)]
    return {"by_state":outcomes,"macro":macro,"placebo":{"min":min(values),"median":statistics.median(values),
            "max":max(values),"below_real":sum(s<macro["real"] for s in values),"n":len(values)}}


def main():
    rows=available()
    controls=swaps(rows)
    result={"state_holdout":evaluate(rows,False,controls),"state_and_forward_year":evaluate(rows,True,controls)}
    write_private_json(ROOT/"shift-sensitivities.json",result)
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
