"""Synthetic QA loss partition prototype; not connected to acquisition."""
from .imagery import qa_for


def partition(scl, red_valid):
    import numpy as np

    if (scl.shape != (64,64) or red_valid.shape != scl.shape
            or not np.issubdtype(scl.dtype,np.integer) or red_valid.dtype != np.dtype(bool)):
        raise ValueError("expected matching synthetic 64x64 integer SCL / boolean red chips")
    good = red_valid & (scl != 0)
    clear, _ = qa_for(scl,[red_valid])
    masks = {
        "red_invalid": ~red_valid,
        "scl_nodata_with_valid_red": red_valid & (scl == 0),
        "cloud_with_valid_red": good & np.isin(scl,[8,9,10]),
        "shadow_with_valid_red": good & (scl == 3),
        "other_rejected_scl_with_valid_red": good & np.isin(scl,[1,11]),
        "clear": clear,
    }
    if not np.all(np.stack(list(masks.values())).sum(axis=0)==1):
        raise ValueError("fixture partition drifted from the frozen QA rule")
    return {name:int(mask.sum()) for name,mask in masks.items()}
