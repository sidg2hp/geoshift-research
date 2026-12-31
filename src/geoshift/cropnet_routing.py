"""Geographically nested routing comparison on the frozen CropNet pilot."""
import hashlib
import json
from pathlib import Path
import statistics

from .cropnet_pilot import STATES
from .cropnet_sensitivities import available, key, predictions
from .cropnet_recovery import ROOT
from .pilot import write_private_json

PROTOCOL=Path(__file__).resolve().parents[2]/"docs/CROPNET_ROUTING_PILOT.md"


def experts(train,test):
    if {r["state"] for r in train}&{r["state"] for r in test}:
        raise ValueError("crop experts must exclude the entire scoring state")
    if {r["fips"] for r in train}&{r["fips"] for r in test}:
        raise ValueError("crop experts found county leakage")
    return (predictions(train,test,lambda r:r["weather"]),
            predictions(train,test,lambda r:r["weather"]+r["visual"]))


def features(row,anchor,fused):
    delta=fused-anchor
    return [*row["weather"],*row["visual"],anchor,fused,delta,abs(delta)]


def train_gates(inner):
    import numpy as np
    from sklearn.linear_model import LogisticRegression,Ridge
    from sklearn.preprocessing import StandardScaler

    weather=np.array([abs(r["yield"]-a) for r,a,_ in inner])
    visual=np.array([abs(r["yield"]-f) for r,_,f in inner])
    gain=weather-visual
    context=np.array([r["weather"][-3:] for r,_,_ in inner])
    full=np.array([features(r,a,b) for r,a,b in inner])
    context_scale=StandardScaler().fit(context)
    full_scale=StandardScaler().fit(full)
    model=Ridge(alpha=10).fit(full_scale.transform(full),gain)
    contextual=Ridge(alpha=10).fit(context_scale.transform(context),gain)
    # Mao et al. Eq. (7), positive-class action is fusion.
    # Weights are normalized by their mean within the source fold.
    scale=full_scale.transform(full)
    weights=np.concatenate((visual,weather))
    if weights.mean()<=0:
        raise ValueError("constant perfect experts give no deferral training signal")
    direct=LogisticRegression(C=.1,solver="lbfgs").fit(
        np.vstack((scale,scale)),np.repeat((0,1),len(scale)),sample_weight=weights/weights.mean())
    return context_scale,full_scale,contextual,model,direct


def evaluate(rows):
    import numpy as np

    outcomes={}
    for state in STATES:
        sources=[r for r in rows if r["state"]!=state]
        test=[r for r in rows if r["state"]==state]
        inner=[]
        for hold in sorted({r["state"] for r in sources}):
            train=[r for r in sources if r["state"]!=hold]
            valid=[r for r in sources if r["state"]==hold]
            a,b=experts(train,valid)
            inner.extend(zip(valid,a,b))
        if {key(r) for r,_,_ in inner}!={key(r) for r in sources} or len(inner)!=len(sources):
            raise ValueError("incomplete inner state-fold provenance")
        sc,fs,context,model,direct=train_gates(inner)
        a,b=experts(sources,test)
        aa,bb=np.asarray(a),np.asarray(b)
        f=fs.transform([features(r,x,y) for r,x,y in zip(test,a,b)])
        y=np.asarray([r["yield"] for r in test])
        choose={
            "anchor":np.zeros(len(test),dtype=bool),
            "always_fuse":np.ones(len(test),dtype=bool),
            "low_disagreement":np.abs(aa-bb)<statistics.median(abs(x-y_) for _,x,y_ in inner),
            "context_gain":context.predict(sc.transform([r["weather"][-3:] for r in test]))>0,
            "full_gain":model.predict(f)>0,
            "mao_logistic":direct.predict_proba(f)[:,1]>.5,
            "oracle":np.abs(bb-y)<np.abs(aa-y),
        }
        outcomes[state]={name:{"mae":float(np.abs(np.where(use,bb,aa)-y).mean()),"fused":int(use.sum())}
                         for name,use in choose.items()}
    return {"by_state":outcomes,
            "macro":{name:statistics.mean(x[name]["mae"] for x in outcomes.values())
                     for name in outcomes[next(iter(outcomes))]},
            "scope":"nominal-window development cross-geography"}


def main():
    rows=available()
    if len(rows)!=96:
        raise ValueError("crop route scope requires frozen 96-row cohort")
    cmd={"protocol_sha256":hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
         "code_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    with (ROOT/"routing-registered.json").open("x") as f:
        f.write(json.dumps(cmd,sort_keys=True)+"\n")
    result=evaluate(rows)
    write_private_json(ROOT/"routing.json",{**cmd,**result})
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
