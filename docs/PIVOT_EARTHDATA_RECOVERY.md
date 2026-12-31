# 2025 Earthdata recovery

The inventory is restricted to the seven LPCLOUD MOD13Q1 Collection
6.1 day-177 granules named in the frozen roster. Their registered
archive size is 1,228,986,489 bytes. Original-file transfers are
accounted for separately from the 48 MiB per-state cap on the
early-season COG range reads.

The recovery command accepts a locally configured Earthdata login
or the seven exact original files in the local Downloads directory.
It checks the CMR-reported size and HDF4 signature and records a
SHA-256 digest for each file. File receipts contain no credentials.
[NASA Earthdata download documentation](https://urs.earthdata.nasa.gov/documentation/for_users/data_access/curl_and_wget)

The native audit verifies the producer identity in the HDF metadata,
the registered 4800 × 4800 sinusoidal grid, the three science layers'
fill values and the NDVI scale. It reads native late-season NDVI,
pixel-reliability rank and per-pixel acquisition day. The early layer
comes from the previously pinned timely archive. Both periods enter
the unchanged common-support QA. The recovered run writes to a
separate output folder. [NASA MOD13Q1 file specification](https://ladsweb.modaps.eosdis.nasa.gov/filespec/MODIS/61/MOD13Q1)

    PYTHONPATH=src .venv/bin/python -m geoshift.modis_pivot_earthdata recover
    PYTHONPATH=src .venv/bin/python -m geoshift.modis_pivot_native_qa audit
    PYTHONPATH=src .venv/bin/python -m geoshift.modis_pivot_native_qa match

The authorized browser session recovered all seven original files.
All matched the recorded sizes and HDF4 signatures, and all seven
received private SHA-256 receipts. The first audit stopped on exact
affine equality between two representations of the same grid.
The recovery audit compares the actual native and early windows at
one micrometre precision, requires identical county masks, then uses
the early transform to index shared blocks. This step resamples no
pixels. The failed audit and mirror timing receipts remain separate.

Matching evaluates the source and target support thresholds without
2025 target labels.

## Completed 2025 gate check

Native-grid QA finished for all 120 frozen target counties. The
completed audit reserved 88.64 MiB of early-period COG ranges
across ten states. All 120 received a pixel-QA disposition, with
33 eligible and 87 below the 70% support floor. The failed first
invocation stopped before its first county receipt.

| State | Planned | Passed pixel QA | Matched |
|---|---:|---:|---:|
| Alabama | 8 | 0 | 0 |
| Colorado | 9 | 9 | 8 |
| Georgia | 12 | 3 | 2 |
| Louisiana | 11 | 2 | 0 |
| Mississippi | 11 | 2 | 0 |
| New York | 14 | 1 | 0 |
| North Carolina | 15 | 4 | 3 |
| South Carolina | 9 | 0 | 0 |
| Texas | 18 | 8 | 5 |
| Virginia | 13 | 4 | 4 |
| Total | 120 | 33 | 22 |

Of the 87 failures, 65 fell below the threshold on early-period
good pixels alone, 18 on both periods individually, and two on
the late period alone. In the remaining two, each period passed
individually while their overlap failed.

The source support check passed with 168 matched, released training
yields. The 2025 target gate failed with 22 matched counties against
the required 30, and only four states with three or more matches
against the required six. The 2025 test did not run. Its target
yields and the original Indiana, Kansas, Kentucky and Michigan
reserve outcomes remain sealed. Keep the original mirror gate
and this recovered native-data result as separate receipts.

The separate [day-161 follow-up](PIVOT_2025_ALTERNATIVE_WINDOW_RESULTS.md)
later cleared support and scored the registered 2025 targets.
