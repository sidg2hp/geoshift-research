"""Small city-held-out development benchmark, with no tuning or test selection."""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import date
import hashlib
import math
from pathlib import Path
import statistics
import subprocess

from .pilot import PRIVATE, read_config, read_private_json, validate_rows, write_private_json


def cell(r):
    # Coarse diagnostic cells, not a footprint/eligibility or independent-block claim.
    x = r["longitude"]*111_320*math.cos(math.radians(45))
    y = r["latitude"]*111_320
    return math.floor(x/2000), math.floor(y/2000)


def support(rows,min_rows):
    return {m: {"rows":len(g), "coarse_2km_cells":len({cell(v) for v in g})}
            for m in sorted({r["market"] for r in rows})
            if len(g := [r for r in rows if r["market"]==m]) >= min_rows and len({cell(v) for v in g})>=4}


def coords_time(r):
    t = date.fromisoformat(r["t0"])
    angle = (t.month-1)*math.tau/12
    return [r["longitude"],r["latitude"],math.sin(angle),math.cos(angle)]


def tabular(r):
    return [r["area_m2"],r["rooms"],*coords_time(r)]


def visual(r):
    x=r["image_features"]
    if len(x)!=16 or any(not math.isfinite(float(v)) for v in x):
        raise ValueError("nonconforming spectral features")
    return list(x)


def fused(r):
    return [*tabular(r),*visual(r)]


def cross_geo(rows, held):
    test=[r for r in rows if r["market"]==held]
    train=[r for r in rows if r["market"]!=held]
    assert train and test
    assert not {r["parcel_id"] for r in train}.intersection(r["parcel_id"] for r in test)
    # Development communes in this fixture are separated by hundreds of kilometres.
    # Fail closed on near-cross-group support before depending on that fact.
    for a in train:
        for b in test:
            dx=(a["longitude"]-b["longitude"])*111_320*math.cos(math.radians(45))
            dy=(a["latitude"]-b["latitude"])*111_320
            if dx*dx+dy*dy < 10_000**2:
                raise ValueError("holdout geometry too close for conservative 10 km guard")
    return train,test


def model_prediction(train,test,fx,backend="CPU"):
    from catboost import CatBoostRegressor
    m=CatBoostRegressor(iterations=120,depth=3,learning_rate=.05,
        loss_function="MAE",random_seed=1729,thread_count=2,
        verbose=False,allow_writing_files=False,task_type=backend,
        **({"devices":"0"} if backend=="GPU" else {}))
    m.fit([fx(r) for r in train],[math.log(r["price_eur"]) for r in train])
    out=[float(y) for y in m.predict([fx(r) for r in test])]
    if len(out)!=len(test) or any(not math.isfinite(y) for y in out):
        raise ValueError("bad model outputs")
    return out


def metrics(test,pred):
    if len(test)!=len(pred) or not pred:
        raise ValueError("comparison requires identical nonempty row length")
    return {
        "log_mae":statistics.mean(abs(math.log(r["price_eur"])-v) for r,v in zip(test,pred)),
        "eur_mae":statistics.mean(abs(r["price_eur"]-math.exp(v)) for r,v in zip(test,pred)),
    }


def macro(cities):
    names=next(iter(cities.values())).keys()
    return {m:{k:statistics.mean(c[m][k] for c in cities.values())
               for k in ("log_mae","eur_mae")} for m in names}


def e2e(rows, include_images):
    cfg=read_config()
    validate_rows(rows,cfg)
    tab_support=support(rows,16)
    if len(tab_support)<2:
        raise ValueError("tabular pilot gate failed: need two development communes, 16 audited sales and four cells each")
    if set(tab_support)!=set(r["market"] for r in rows):
        raise ValueError("one development commune lacks support; no silent dropping")
    img=[r for r in rows if r.get("image_features") is not None]
    img_support=support(img,12)
    img_gate=include_images and len(img_support)>=2 and set(img_support)==set(tab_support)=={r["market"] for r in rows}
    if img_gate:
        for r in img:
            visual(r)
    table,matched,deployment={},{},{}
    for city in sorted(tab_support):
        train,test=cross_geo(rows,city)
        prices=[math.log(r["price_eur"]) for r in train]
        tab=model_prediction(train,test,tabular)
        table[city]={
            "source_median":metrics(test,[statistics.median(prices)]*len(test)),
            "coords_t0":metrics(test,model_prediction(train,test,coords_time)),
            "structural_geo_t0":metrics(test,tab),
        }
        if img_gate:
            imtrain,imtest=cross_geo(img,city)
            tm=model_prediction(imtrain,imtest,tabular)
            fm=model_prediction(imtrain,imtest,fused)
            matched[city]={"matched_T":metrics(imtest,tm),"matched_F":metrics(imtest,fm)}
            f_lookup=dict(zip((r["sale_id"] for r in imtest),fm))
            fall=[f_lookup.get(r["sale_id"],base) for r,base in zip(test,tab)]
            deployment[city]={"all_eligible_T":metrics(test,tab),"always_fuse_if_image_available":metrics(test,fall)}
    result={
        "status":"development_exploratory_not_confirmatory",
        "tabular_support":tab_support,"image_support":img_support,
        "image_rows_by_market":dict(Counter(r["market"] for r in img)),
        "tabular_city":table,"tabular_macro":macro(table),
        "images_status":("matched_development_evaluated" if img_gate else
                         "not_requested" if not include_images else "insufficient_verified_image_rows_or_spatial_cells"),
        "fit":{"seed":1729,"model":"CPU CatBoost MAE, 120 trees, depth 3, learning rate .05","fit_stage":"leave-one-development-commune-out"},
    }
    if img_gate:
        result.update({"matched_city":matched,"matched_macro":macro(matched),
                       "deployment_city":deployment,"deployment_macro":macro(deployment)})
    return result


def verify_image_export(rows, base, manifest, chip_folder=None, require_complete=False):
    from .imagery import key_for

    added = {"image_status", "chip_key", "chip_sha256", "image_features",
             "scene_id", "scene_acquired", "image_qa_accepted"}
    original = {key_for(r): r for r in base}
    exported = {key_for(r): r for r in rows}
    attempts = manifest["attempts"]
    if (len(original) != len(base) or len(exported) != len(rows)
            or original.keys() != exported.keys() or not attempts.keys() <= original.keys()):
        raise ValueError("imagery export has missing, duplicate or unknown sales")
    if require_complete and (len(original) != 96 or attempts.keys() != original.keys()):
        raise ValueError("expanded imagery acquisition is incomplete")
    for key, row in exported.items():
        if {k:v for k,v in row.items() if k not in added} != original[key]:
            raise ValueError("imagery export changed original sale fields")
        attempt = attempts.get(key)
        status = attempt["status"] if attempt is not None else "not_in_bounded_image_sample"
        fields = added if status == "accepted" else {"image_status"}
        if (row.get("image_status") != status or added.intersection(row) != fields
                or (status == "accepted" and row["image_qa_accepted"] is not True)):
            raise ValueError("imagery export is stale or inconsistent with manifest")
    verify_image_manifest(rows, manifest, chip_folder)


def valid_qa(qa, min_clear, min_valid):
    if not isinstance(qa, dict):
        return False
    return all(type(qa.get(field)) in (int, float) and minimum <= qa[field] <= 1
               for field, minimum in (("clear", min_clear), ("spatial_valid", min_valid)))


def verify_image_manifest(rows, manifest, chip_folder=None):
    from .imagery import ASSETS, COLLECTION, MIN_CLEAR, MIN_VALID, key_for
    if (manifest["collection"]!=COLLECTION or manifest.get("footprint_policy")!="catalog_native_red_scl_v1"
        or manifest["scl_rule"]!={"min_valid":MIN_VALID,"min_clear":MIN_CLEAR}):
        raise ValueError("unexpected image manifest contract")
    for r in rows:
        if r.get("image_status") != "accepted":
            continue
        key=key_for(r)
        a=manifest["attempts"].get(key,{})
        if (r["chip_key"]!=key or a.get("status")!="accepted"
            or a.get("effective_t0")!=r["t0"] or a.get("scene_id")!=r["scene_id"]
            or a.get("scene_acquired")!=r["scene_acquired"] or a.get("chip_sha256")!=r["chip_sha256"]
            or a.get("features")!=r["image_features"] or set(a.get("assets",{}))!=set(ASSETS)
            or not valid_qa(a.get("qa"), MIN_CLEAR, MIN_VALID)):
            raise ValueError("private imagery manifest failed provenance match")
        chip=(chip_folder or PRIVATE/"chips")/(key+".npz")
        if not chip.is_file() or hashlib.sha256(chip.read_bytes()).hexdigest()!=r["chip_sha256"]:
            raise ValueError("private chip missing or wrong digest")


def main():
    from importlib.metadata import version
    p=argparse.ArgumentParser()
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--images",action="store_true")
    mode.add_argument("--expanded-tabular",action="store_true")
    mode.add_argument("--expanded-images",action="store_true")
    args=p.parse_args()
    expanded=args.expanded_tabular or args.expanded_images
    images=args.images or args.expanded_images
    prefix="expanded-v1/" if expanded else ""
    if expanded and read_private_json(prefix+"audit-progress.json")["status"]!="audit_complete_not_scored":
        raise ValueError("expanded audit is incomplete")
    file=prefix+("sales-with-images.json" if images else "sales.json")
    rows=read_private_json(file)
    if images:
        verify_image_export(rows,read_private_json(prefix+"sales.json"),
                            read_private_json(prefix+"chip-manifest.json"),
                            PRIVATE/prefix/"chips",require_complete=expanded)
    result=e2e(rows,images)
    result["manifest_sha256"]=hashlib.sha256((PRIVATE/file).read_bytes()).hexdigest()
    result["catboost_version"]=version("catboost")
    result["git"]=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    result["median_price_bands_eur"]={m:int(round(statistics.median(r["price_eur"] for r in rows if r["market"]==m),-4))
                                  for m in result["tabular_support"]}
    output=PRIVATE/prefix/("score-with-images.json" if images else "score-tabular.json")
    write_private_json(output,result)
    # Only safe cohort counts and coarse aggregate MAE metrics, never per-sale data.
    print("Cohort counts:",result["tabular_support"])
    for k in ("tabular_macro","matched_macro","deployment_macro"):
        if k in result:
            print(k,{m:{v:round(n,5 if v=="log_mae" else 0) for v,n in scores.items()}
                     for m,scores in result[k].items()})
    print("Imagery gate:",result["images_status"])


if __name__=="__main__":
    main()
