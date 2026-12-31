"""Development-only paired error dispersion for planning a larger aerial test."""
from collections import defaultdict
import json
import math
import statistics

from .aerial import PIXELS
from .aerial_pilot import CHIP, matched_shuffle
from .aerial_encoder import OUT, cohort
from .benchmark import cross_geo, model_prediction, tabular
from .imagery import key_for
from .pilot import write_private_json

RNG_SEED = 1729
DRAWS = 4000


def paired_losses(rows):
    from sklearn.decomposition import PCA

    swapped = matched_shuffle(rows)
    if swapped is None:
        raise ValueError("registered aerial matching is infeasible")
    groups = {}
    for market in sorted({r["market"] for r in rows}):
        train,test = cross_geo(rows,market)
        allrows = train+test
        pca = PCA(n_components=8,svd_solver="full").fit([r["summary"] for r in train])
        real = dict(zip((key_for(r) for r in allrows),pca.transform([r["summary"] for r in allrows])))
        fake = dict(zip((key_for(r) for r in allrows),pca.transform([swapped[key_for(r)] for r in allrows])))
        truth = [math.log(r["price_eur"]) for r in test]
        base = model_prediction(train,test,tabular)
        own = model_prediction(train,test,lambda r:[*tabular(r),*real[key_for(r)]])
        other = model_prediction(train,test,lambda r:[*tabular(r),*fake[key_for(r)]])
        blocks = defaultdict(list)
        for row,y,t,v,w in zip(test,truth,base,own,other):
            cell = ((row["x"]+CHIP//2)//PIXELS,(row["y"]+CHIP//2)//PIXELS)
            own_loss = abs(y-v)
            blocks[cell].append((abs(y-t)-own_loss,abs(y-w)-own_loss))
        groups[market] = list(blocks.values())
    return groups


def summarize(groups):
    import numpy as np

    rng = np.random.default_rng(RNG_SEED)
    experiments = []
    for _ in range(DRAWS):
        fold_means = []
        for blocks in groups.values():
            indices = rng.integers(len(blocks),size=len(blocks))
            resampled = [row for i in indices for row in blocks[i]]
            fold_means.append(list(map(statistics.mean,zip(*resampled))))
        experiments.append(list(map(statistics.mean,zip(*fold_means))))
    diagnostics = {}
    for name, draws in zip(("anchor_minus_real","shuffle_minus_real"),zip(*experiments)):
        q = np.quantile(draws,[.025,.5,.975])
        diagnostics[name] = {"block_resample_quantiles":[float(v) for v in q],
                             "sd":statistics.stdev(draws)}
    return {"commune_cell_counts":{market:len(blocks) for market,blocks in groups.items()},
            "conditional_dispersion":diagnostics,"draws":DRAWS}


def main():
    embeddings = json.loads((OUT/"embeddings.json").read_text())
    rows = [{**row,"summary":embeddings[key_for(row)]} for row,_ in cohort()]
    groups = paired_losses(rows)
    result = summarize(groups)
    old = json.loads((OUT/"summary.json").read_text())["macro"]
    actual = {k:statistics.mean(statistics.mean(row[i] for block in city for row in block)
                                for city in groups.values())
              for i,k in enumerate(("anchor_minus_real","shuffle_minus_real"))}
    if (not math.isclose(actual["anchor_minus_real"],old["anchor"]["log_mae"]-old["real"]["log_mae"],
                         abs_tol=1e-12)
            or not math.isclose(actual["shuffle_minus_real"],old["shuffle"]["log_mae"]-old["real"]["log_mae"],
                                 abs_tol=1e-12)):
        raise ValueError("replayed contrast differed from stored encoder score")
    result["actual"]=actual
    write_private_json(OUT/"paired-dispersion.json",result)
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
