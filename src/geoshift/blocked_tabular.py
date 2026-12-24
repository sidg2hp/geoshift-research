"""Descriptive cell-balanced sensitivity, on fixed held-out development predictions."""
import argparse
from collections import defaultdict
import math
from statistics import mean, median
import subprocess

from .benchmark import cell, coords_time, cross_geo, model_prediction, tabular
from .pilot import PRIVATE, read_config, read_private_json, validate_rows, write_private_json


def blocked_summary(groups):
    means = [mean(block) for block in groups]
    if len(means) < 4:
        raise ValueError("too few cells for deletion diagnostic")
    unblocked = [mean(means[:i] + means[i+1:]) for i in range(len(means))]
    return {"cells": len(means), "cell_balanced_log_mae": mean(means),
            "delete_one_cell_min": min(unblocked), "delete_one_cell_max": max(unblocked)}


def run(rows, backend):
    result = {}
    if len(rows) != 96:
        raise ValueError("expected the frozen development cohort")
    for city in ("Bordeaux", "Nantes", "Toulouse"):
        train, test = cross_geo(rows, city)
        if len(test) != 32 or len(train) != 64:
            raise ValueError("unexpected fixed city cohort size")
        y = [math.log(r["price_eur"]) for r in test]
        values = {"source_median":[median(math.log(r["price_eur"]) for r in train)] * len(test),
                  "coords_t0":model_prediction(train,test,coords_time,backend),
                  "structural_geo_t0":model_prediction(train,test,tabular,backend)}
        result[city] = {}
        for name, predictions in values.items():
            blocks = defaultdict(list)
            for row, observed, predicted in zip(test,y,predictions,strict=True):
                blocks[cell(row)].append(abs(observed - predicted))
            result[city][name] = blocked_summary(list(blocks.values()))
        blocks = defaultdict(list)
        for row, observed, structural, anchor in zip(
                test,y,values["structural_geo_t0"],values["source_median"],strict=True):
            blocks[cell(row)].append(abs(observed - structural) - abs(observed - anchor))
        result[city]["paired_structural_minus_median"] = blocked_summary(list(blocks.values()))
    macro = {name:mean(d[name]["cell_balanced_log_mae"] for d in result.values())
             for name in result["Bordeaux"]}
    return {"backend": backend, "cities": result, "macro_cell_balanced": macro,
            "scope": "fixed-development-only; deletion ranges are not confidence intervals"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["CPU","GPU"], required=True)
    args = parser.parse_args()
    if read_private_json("expanded-v1/audit-progress.json")["status"] != "audit_complete_not_scored":
        raise ValueError("expanded audit is incomplete")
    rows = read_private_json("expanded-v1/sales.json")
    validate_rows(rows,read_config())
    result = run(rows,args.backend)
    result["git"] = subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    write_private_json(PRIVATE/"expanded-v1"/f"blocked-tabular-{args.backend.lower()}.json",result)
    print("Aggregate development sensitivity:", result)
