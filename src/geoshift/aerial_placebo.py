"""Compare the frozen real-image model against multiple plausible image swaps."""
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import statistics

from .aerial import PIXEL_METRES
from .aerial_encoder import OUT, cohort
from .benchmark import cross_geo, metrics, model_prediction, tabular
from .imagery import key_for
from .pilot import write_private_json

N = 32
SEED = 1729
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/AERIAL_PLACEBO_SENSITIVITY.md"


def assignments(rows):
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    rng = np.random.default_rng(SEED)
    groups = []
    for market in sorted({r["market"] for r in rows}):
        group = [r for r in rows if r["market"] == market]
        costs = np.full((len(group),len(group)),np.inf)
        for i,row in enumerate(group):
            for j,donor in enumerate(group):
                distance = PIXEL_METRES*math.hypot(row["x"]-donor["x"],row["y"]-donor["y"])
                days = abs((date.fromisoformat(row["sale_day"])-date.fromisoformat(donor["sale_day"])).days)
                if distance>=200 and row["latest"].year==donor["latest"].year:
                    costs[i,j] = distance+10*days
        groups.append(([key_for(r) for r in group],costs))
    result = []
    for _ in range(N):
        assignment = {}
        for keys,costs in groups:
            left,right = linear_sum_assignment(costs+rng.uniform(0,1500,costs.shape))
            assignment.update({keys[i]:keys[j] for i,j in zip(left,right)})
        result.append(assignment)
    return result


def distribution(values,actual):
    return {"min":min(values),"median":statistics.median(values),"max":max(values),
            "below_real":sum(v<actual for v in values),"real":actual}


def main():
    from sklearn.decomposition import PCA

    pairs = list(cohort())
    rows = [r for r,_ in pairs]
    vectors = json.loads((OUT/"embeddings.json").read_text())
    if vectors.keys()!={key_for(r) for r in rows}:
        raise ValueError("embedding cohort changed")
    actual = json.loads((OUT/"summary.json").read_text())
    choices = assignments(rows)
    manifest = {"protocol_sha256":hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
                "embeddings_sha256":hashlib.sha256((OUT/"embeddings.json").read_bytes()).hexdigest(),
                "assignments":choices}
    if (OUT/"placebo-assignments.json").exists():
        if json.loads((OUT/"placebo-assignments.json").read_text())!=manifest:
            raise ValueError("placebo assignments drifted")
    else:
        write_private_json(OUT/"placebo-assignments.json",manifest)
    values = {}
    for market in sorted({r["market"] for r in rows}):
        train,test = cross_geo(rows,market)
        allrows = train+test
        pca = PCA(n_components=8,svd_solver="full").fit([vectors[key_for(r)] for r in train])
        features = dict(zip((key_for(r) for r in allrows),pca.transform([vectors[key_for(r)] for r in allrows])))
        scores = []
        for donor in choices:
            preds = model_prediction(train,test,lambda r: [*tabular(r),*features[donor[key_for(r)]]])
            scores.append(metrics(test,preds)["log_mae"])
        values[market] = scores
    summary = {"n_assignments":len(choices),"n_distinct":len({tuple(sorted(c.items())) for c in choices}),
               "by_commune":{m:distribution(v,actual["by_commune"][m]["real"]["log_mae"])
                             for m,v in values.items()},
               "macro":distribution(list(map(statistics.mean,zip(*values.values()))),actual["macro"]["real"]["log_mae"])}
    write_private_json(OUT/"placebo-summary.json",summary)
    print(json.dumps(summary,sort_keys=True))


if __name__=="__main__":
    main()
