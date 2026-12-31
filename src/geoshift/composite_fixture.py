"""Scene selection and calibrated common-grid compositing."""
from dataclasses import dataclass
from datetime import date, timedelta

from .imagery import MIN_CLEAR, MIN_VALID
from .pilot import eligible_scene, utc_datetime

MAX_SCENES = 3
MIN_OBSERVATIONS = 2
WINDOW_DAYS = 90


class InsufficientCompositeSupport(ValueError):
    """Fixed spatial or clear support thresholds were not met."""


@dataclass(frozen=True)
class Scene:
    id: str
    acquired: str
    eligible_native_footprint: bool


def select_scenes(scenes, t0):
    boundary = date.fromisoformat(t0) - timedelta(days=WINDOW_DAYS)
    seen = {}
    for scene in scenes:
        if not scene.id or type(scene.eligible_native_footprint) is not bool:
            raise ValueError("malformed scene provenance")
        utc_datetime(scene.acquired)
        if scene.id in seen and seen[scene.id] != scene:
            raise ValueError("conflicting duplicate scene metadata")
        seen[scene.id] = scene
    eligible = [s for s in seen.values() if s.eligible_native_footprint
                and utc_datetime(s.acquired).date() >= boundary
                and eligible_scene(s.acquired,t0)]
    by_day = {}
    for scene in sorted(eligible,key=lambda s:(-utc_datetime(s.acquired).timestamp(),s.id)):
        by_day.setdefault(utc_datetime(scene.acquired).date(),scene)
    return list(by_day.values())[:MAX_SCENES]


def common_grid_median(stack, valid, clear, grid_ids):
    """Median on identical-grid calibrated optical bands."""
    import numpy as np

    if (stack.ndim != 4 or stack.shape[1:] != (4,64,64)
        or not MIN_OBSERVATIONS <= len(stack) <= MAX_SCENES
        or not np.issubdtype(stack.dtype,np.floating)
        or valid.shape != (len(stack),64,64) or clear.shape != valid.shape
        or valid.dtype != np.dtype(bool) or clear.dtype != np.dtype(bool)
        or len(grid_ids)!=len(stack) or not grid_ids[0] or len(set(grid_ids))!=1
        or np.any(clear & ~valid)
        or not np.isfinite(stack[np.broadcast_to(valid[:,None],stack.shape)]).all()):
        raise ValueError("missing support or incompatible grid, bands, validity or reflectance")
    spatial_support = valid.sum(axis=0)>=MIN_OBSERVATIONS
    clear_support = clear.sum(axis=0)>=MIN_OBSERVATIONS
    if spatial_support.mean()<MIN_VALID or clear_support.mean()<MIN_CLEAR:
        raise InsufficientCompositeSupport("composite insufficient fixed spatial/clear support")
    composite = np.full((4,64,64),np.nan)
    # Every included observation contributes the same four-band vector; no
    # per-band scene or fallback values at unsupported pixels.
    include=clear[:,None,clear_support]
    composite[:,clear_support]=np.nanmedian(np.where(include,stack[:,:,clear_support],np.nan),axis=0)
    return composite,clear_support
