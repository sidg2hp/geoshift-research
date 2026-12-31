"""Frozen local aerial encoder sensitivity on the registered development pilot."""
from collections import Counter
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import statistics

from .aerial import PIXEL_METRES
from .aerial_pilot import ROOT as PILOT, cells_for, chip_at, frozen_rows, get_tile, matched_shuffle
from .benchmark import cross_geo, macro, metrics, model_prediction, tabular
from .imagery import key_for
from .pilot import PRIVATE, write_private_json

MODEL = PRIVATE.parent / "aerial-encoder"
OUT = PRIVATE / "aerial-encoder-v1"
MODEL_SHA = "ae1e99fcefd534ed978cdeb8326f08030c96e28b7a81ffcbc98a857c84d14be1"
REVISION = "ed25f3a31f01632728cabb09d1542f84ab7b0056"
PROTOCOL = Path(__file__).resolve().parents[2] / "docs/AERIAL_ENCODER_SENSITIVITY.md"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def cohort():
    footprints = json.loads((PILOT/"whole-footprint-audit.json").read_text())
    eligibility = json.loads((PILOT/"eligibility.json").read_text())
    rows = frozen_rows()
    if (len(rows)!=48 or {key_for(r) for r,_,_ in rows}!=set(footprints["rows"])
            or set(eligibility)!=set(footprints["rows"])
            or set(footprints["rows"].values())!={"whole_footprint"}
            or any(entry["state"]!="eligible" for entry in eligibility.values())):
        raise ValueError("encoder scope requires identical fully audited 48-chip cohort")
    cells = set().union(*(cells_for(x,y) for _,x,y in rows))
    tiles = {c:get_tile(c) for c in sorted(cells)}
    for row,x,y in rows:
        chip,state = chip_at(x,y,date.fromisoformat(row["t0"]),tiles)
        if state!="eligible":
            raise ValueError("aerial chip replay failed")
        latest = max(tiles[c][2] for c in cells_for(x,y))
        yield {**row,"x":x,"y":y,"latest":latest},chip


def encoder():
    import torch
    from safetensors.torch import load_file
    from transformers import Dinov2Config, Dinov2Model

    weights = MODEL/"model.safetensors"
    if digest(weights)!=MODEL_SHA:
        raise ValueError("DINOv2 checkpoint hash mismatched")
    config = Dinov2Config.from_json_file(MODEL/"config.json")
    if (config.hidden_size,config.num_hidden_layers,config.patch_size)!=(384,12,14):
        raise ValueError("unexpected DINOv2 configuration")
    torch.set_num_threads(2)
    model = Dinov2Model(config)
    state = load_file(weights)
    expected = set(model.state_dict())
    if set(state)!=expected:
        lifted = {name.removeprefix("dinov2."):v for name,v in state.items()}
        if set(lifted)!=expected:
            raise ValueError("unexpected DINOv2 checkpoint keys")
        state = lifted
    model.load_state_dict(state,strict=True)
    return model.eval()


def rgb_tensor(chip):
    import numpy as np
    from PIL import Image

    mean = np.array((0.485,0.456,0.406),dtype=np.float32)
    std = np.array((0.229,0.224,0.225),dtype=np.float32)
    rgb = np.moveaxis(chip,0,-1)
    rgb = np.where(np.isfinite(rgb),rgb,mean*255)
    image = Image.fromarray(np.rint(rgb).astype(np.uint8))
    pixels = np.asarray(image.resize((224,224),Image.Resampling.BICUBIC),dtype=np.float32)/255
    return np.moveaxis((pixels-mean)/std,-1,0)


def score(rows):
    import numpy as np
    from sklearn.decomposition import PCA

    placebo = matched_shuffle(rows)
    if placebo is None:
        raise ValueError("aerial encoder requires the fixed image placebo")
    results, gains = {}, {}
    for market in sorted({r["market"] for r in rows}):
        train,test = cross_geo(rows,market)
        pca = PCA(n_components=8,svd_solver="full")
        pca.fit(np.asarray([r["summary"] for r in train]))
        paired = train+test
        real = dict(zip((key_for(r) for r in paired),pca.transform([r["summary"] for r in paired])))
        swapped = dict(zip((key_for(r) for r in paired),pca.transform([placebo[key_for(r)] for r in paired])))
        anchor = model_prediction(train,test,tabular)
        fusion = model_prediction(train,test,lambda r: [*tabular(r),*real[key_for(r)]])
        shuffle = model_prediction(train,test,lambda r: [*tabular(r),*swapped[key_for(r)]])
        results[market] = {"anchor":metrics(test,anchor),"real":metrics(test,fusion),
                           "shuffle":metrics(test,shuffle)}
        base_loss = [abs(math.log(r["price_eur"])-p) for r,p in zip(test,anchor)]
        real_loss = [abs(math.log(r["price_eur"])-p) for r,p in zip(test,fusion)]
        delta = [b-a for a,b in zip(real_loss,base_loss)]
        counts = Counter("improved" if d>1e-12 else "degraded" if d < -1e-12 else "tie" for d in delta)
        gains[market] = {**counts,"mean_gain":statistics.mean(delta),
                         "oracle_gain":statistics.mean(max(v,0) for v in delta)}
    return {"by_commune":results,"macro":macro(results),"gain_diagnostic":gains}


def main():
    import torch

    provenance = {"revision":REVISION,"model_sha256":MODEL_SHA,
                  "model_config_sha256":digest(MODEL/"config.json"),
                  "protocol_sha256":digest(PROTOCOL),"source_sha256":digest(Path(__file__)),
                  "pilot_registration":digest(PILOT/"registration.json"),
                  "eligibility_sha256":digest(PILOT/"eligibility.json"),
                  "footprint_audit_sha256":digest(PILOT/"whole-footprint-audit.json")}
    OUT.mkdir(exist_ok=True)
    with (OUT/"started").open("x") as marker:
        marker.write(json.dumps(provenance,sort_keys=True)+"\n")
    model = encoder()
    rows = []
    with torch.inference_mode():
        for row,chip in cohort():
            result = model(pixel_values=torch.from_numpy(rgb_tensor(chip)).unsqueeze(0))
            feature = result.last_hidden_state[0,0].detach().numpy()
            if feature.shape!=(384,) or not torch.isfinite(torch.from_numpy(feature)).all():
                raise ValueError("invalid frozen aerial embedding")
            rows.append({**row,"summary":feature.tolist()})
    write_private_json(OUT/"embeddings.json",{key_for(r):r["summary"] for r in rows})
    out = {"status":"post_pilot_exploratory", "provenance":provenance,**score(rows)}
    write_private_json(OUT/"summary.json",out)
    print(json.dumps(out,sort_keys=True),flush=True)


if __name__=="__main__":
    main()
