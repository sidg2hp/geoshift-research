# Independent NASS geography screen

**Stopped before acquisition.** Two states and 20 potential matched recipients cleared the state rules. The design needed at least six states and 30 potential recipients. No target imagery, weather or study-period labels were requested. The original reserve remained sealed. This study supplies no directional replication evidence.

The [separate local registration](PIVOT_NASS_GEOGRAPHY_PREREGISTRATION.md) froze on 29 December 2026 at 16:01:31 IST before processing county histories. The [Cornell source stop](PIVOT_INDEPENDENT_GEOGRAPHY_RESULTS.md) is unchanged. We used the pre-origin [CY-Bench v1.8 release](https://zenodo.org/records/15008945) of March 11, 2025 and the documented [USDA NASS survey extraction and conversion](https://github.com/WUR-AI/AgML-CY-Bench/tree/a99503d4e64e304a0d7bf913e704c7c0cf6b7b39/data_preparation/crop_statistics_US). The underlying annual series is county corn grain yield in bushels per acre, all practices. The archive stores tonnes per hectare. We divided by 0.0628. No missing yields were filled. Sparse coverage refers to the archived benchmark and this window, not all NASS records.

## Outcome-blind support

All 108 source counties had at least three observed years in 2017–2020. Candidate counts follow. Potential counts are recipients in a one-to-one partial permutation, not unordered pairs. Quality is neutral for this capacity check only.

| State | Three or more years | Census geometry | After spacing | Potential | Qualifies |
|---|---:|---:|---:|---:|---|
| Delaware | 3 | 3 | 3 | 2 | No |
| Idaho | 8 | 8 | 7 | 7 | No |
| Maryland | 19 | 19 | 9 | 9 | Yes |
| Oklahoma | 14 | 14 | 12 | 11 | Yes |
| Other 18 states | 0 | 0 | 0 | 0 | No |
| All candidates | 44 | 44 | 31 | 29 | 2 states |
| Qualifying states | 33 | 33 | 21 | 20 | Below both minima |

The zero-history group comprises AZ, CA, CT, FL, ME, MA, MT, NV, NH, NJ, NM, OR, RI, UT, VT, WA, WV and WY. Zero means no county met the historical minimum. Only three states could supply eight counties even before the 45 km spacing rule. Idaho then lost one. Matching retained the 50–250 km and 35 bu/acre bounds. No donor map from this screen was used to forecast. Actual pixel quality, support-share matching and observed outcome gates were never evaluated.

## Checks and limits

The member range replay reproduced the SHA-256 and retained records. Independent enumeration of assignments by dynamic programming reproduced the maximum counts. A post-screen comparison on the original training geographies only found 3 of 108 medians equal within 1e-7 bu/acre to the older CropNet snapshot restricted to the same years. The median absolute difference was 0.00318 bu/acre. Stored yields lay on a 0.001 t/ha grid. Of 390 shared annual observations, 332 differences fit within half a grid step after conversion and 58 exceeded it, with a maximum difference of 1.90 bu/acre. The excess discrepancies are unresolved. No values were replaced. Yield magnitudes cannot increase the number of states with enough historical observations in this fixed archive.

## Replay

Run the following with the original local receipts present.

    PYTHONPATH=src .venv/bin/python -m geoshift.modis_nass_geography
    PYTHONPATH=src .venv/bin/python -m geoshift.modis_nass_audit

The private run folder is private/dev-pilot/modis-pivot-replication-v1/nass-geography-v1. The member range and CRC were verified, without downloading the entire global archive. Files are independently pinned below.

| Item | SHA-256 |
|---|---|
| Registration | d04fc4928b771ef429c51b7427bacd63655534dfde4559de41df824fbca78113 |
| Compressed local member range | e87519b30b822dc66d25b4a4afa28a00ca1b28103de6af083c7516a209c2ed82 |
| Restricted histories | 677f3cbed5e779be985bed1f88d4e26b48500fbd263867a507ba729c1ac1553e |
| Screen | 7cf7322ba6a75bd1264ef5b5817f060989498f9109c4f3f97abf755ea48be90e |
