# Temporal replication, 2026 archive audit

The [local registration](PIVOT_TEMPORAL_2026_PREREGISTRATION.md) was frozen on 29 December 2026 at 22:40:39 IST, before querying 2026 inputs. It reconstructs July 25, 2026 at 00 UTC. This is the next season on the original geography, not a prospective forecast made in July or a new geographic holdout.

| Stage | Verified evidence |
|---|---|
| Source | 108 counties, six states, 165 released matched training rows |
| Target | Same 120 counties in ten states, original reserve excluded |
| Operational HRRR | 16 of 16 cycles, 32 verified messages, 39,722,944 bytes, complete for 120 counties |
| Mirror | All 42 layers modified October 14, 2026, after cutoff. No late mirror pixels used |
| NASA LPCLOUD | Seven day-161 originals inserted July 7, seven day-177 originals inserted July 14. CMR inventory size 2,453,209,861 bytes |
| Original pixel QA | All 14 HDF4 files verified. 65 eligible and 55 below the 70% floor |
| Match and score | 58 matched across nine states. Eight states have at least three. All 120 forecasts locked. No 2026 outcomes opened |

The public [NOAA archive](https://registry.opendata.aws/noaa-hrrr-pds/) operational extraction passed. The separate scaled nClimGrid archive lacked the April–July 2026 county files at this check. We did not substitute another product. Timely [NASA CMR](https://cmr.earthdata.nasa.gov/search/) provider metadata alone cannot establish pixel eligibility. The [NASS county estimates program](https://www.nass.usda.gov/Surveys/Guide_to_NASS_Surveys/County_Agricultural_Production/) ordinarily publishes corn estimates the following year. We have no confirmed 2026 county release for scoring.

Registration SHA-256 is 1aae1e812efef6d2ecc9a94402c783c1e47ceb0f6adf409325958b53eec9aa16. Receipts live under temporal-2026-v1, separate from the 2025 comparison and both geographic stops. The archive stage can be checked with PYTHONPATH=src .venv/bin/python -m geoshift.modis_temporal_2026 inventory.

## Prediction lock, 30 December 2026 IST

All 14 protected originals matched the CMR sizes. We recorded local SHA-256 hashes and verified internal granule IDs, native transforms, layer shapes, fills and NDVI scaling. Across the 120 buffered interiors, 2,447,630 of 3,941,833 cells were jointly good. The 70% threshold applies separately to each county.

| State | Eligible | Matched recipients |
|---|---:|---:|
| AL | 4 | 2 |
| CO | 8 | 6 |
| GA | 8 | 8 |
| LA | 0 | 0 |
| MS | 8 | 7 |
| NC | 8 | 8 |
| NY | 7 | 6 |
| SC | 5 | 5 |
| TX | 6 | 5 |
| VA | 11 | 11 |
| Total | 65 | 58 |

An independent check of all 58 directed assignments found within-state distances of 50.40–224.35 km, a maximum coverage gap of 0.14919 and a maximum historical median gap of 34.1 bu/acre. These assignments share donors in cycles. They are not independent pairs.

The operational forecast lock uses the same 196 source rows, 165 matched training rows and 169 cross-fitted Mao examples. The 62 unmatched counties use the weather and history fallback in the matched arms. Recompute from the private originals with `PYTHONPATH=src .venv/bin/python -m geoshift.modis_temporal_2026 predict`. The procedure repeats pixel QA and matching and checks equality against existing receipts.

The forecast-lock.json SHA-256 is `aa5e50a2d215474e3a1ff96fe5c55b1e6b517226f1520e11fc7f997b1db22b3f`. No target outcomes were requested. Scoring requires the registered release, snapshot and observed-support checks. The original reserve remains sealed.
