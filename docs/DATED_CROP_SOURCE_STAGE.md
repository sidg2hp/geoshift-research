# Pixel-dated crop imagery source stage

The nominal CropNet panel found a small visual advantage, but its image
files lack contributing capture times. Its exploratory router did not
beat always fusing. A stronger development panel therefore starts with
a dated source and a spatial quality audit. Keep its endpoint distinct
from the packaged CropNet RGB sensitivity.

Use NASA Terra `MOD13Q1.061` with the public Planetary Computer archive.
Retain the exact STAC item, NDVI calibration, platform and collection,
tile grid, QA values, and per-pixel source day. Require the full nominal
composite interval to end strictly before the model cutoff and every
included pixel's day of year to fall in that interval. Join only
co-registered native cells. Require positive support at an a priori
coverage floor and record both its effective spatial footprint and any
nonrepresentative missing support. Distinguish observations taken
before the cutoff from proof that the exact archive asset was public
then. No cloud quality estimate can be inferred from CropNet RGB palette
alone.

Before collecting another set of county outcomes, test public coarse
reference windows in candidate regions. Give development states fresh
draws or later years, group nearby counties and sensor-date reuse for
evaluation, and seal entirely disjoint states before selection. Keep
weather history and optional imagery window at equal declared cutoffs
for every method. First reproduce fixed fusion against structural
weather-only and a paired within-season local image swap. Test any
routing refinement only after a dated, geographically robust visual
effect survives these controls. No change to the current housing gate.

[NASA MOD13Q1.061](https://doi.org/10.5067/MODIS/MOD13Q1.061)
· [Product date and QA fields](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD13Q1)

The first anonymous reference read joined NDVI, pixel reliability and
composite day of year on an identical native grid. It read 573,440
reserved range bytes from the Terra item
`MOD13Q1.A2022145.h11v04.061.2022168103146`. Five of 64 pixels had good
quality and complete data under the strict quality filter, and all five
were acquired on 2022-05-28, before the 2022-06-10 cut. The exact catalog
record, COG identities, ETags, and expected full sizes are preserved.
This proves date access on that window only. The low good-pixel count
motivates the coarse coverage audit before committing to a county panel.

I cached the official 2022 Census cartographic county boundaries and
verified all 3,235 GEOID keys against concatenated state and county
codes. The unlabeled candidate states Minnesota, Missouri, South
Dakota and Wisconsin contain 87, 115, 66 and 72 county records. These
are source inventory counts without inspecting new yield outcomes. The
simplified boundaries are a sampling frame. Use an interior buffer or
the detailed TIGER/Line product when defining exact chip support, and
check source-year county-code compatibility before admitting a panel.
[U.S. Census boundary source](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.2022.html)

## Four-region public coverage check

The audit read two 32 × 32 native windows at each public reference point.
It resolved unique Terra items by projecting the point into the native
grid and checking that a complete window fit before reading. Bounding-box
intersection in geographic coordinates alone returned an extra item at
the South Dakota point. Each window had complete joint NDVI, reliability
and observation-day data. Every joint pixel's day was in its item's
nominal interval. Good pixels had reliability rank zero.

| Reference state | May 25–June 9 good pixels | June 26–July 11 good pixels |
|---|---:|---:|
| Minnesota | 910 / 1,024 | 1,024 / 1,024 |
| Wisconsin | 838 / 1,024 | 1,024 / 1,024 |
| South Dakota | 1,024 / 1,024 | 1,024 / 1,024 |
| Missouri | 1,016 / 1,024 | 1,024 / 1,024 |

The observed good pixels span May 26 through July 11, strictly before
the July 15 decision cutoff in this audit. The eight windows cost
4,407,296 reserved range bytes across 18 pinned COGs. The local script
and receipt are `private/modis-source-audit/coverage_native.py` and
`private/modis-source-audit/public-coverage.json`. The reference windows
establish that strict date and QA checks are feasible. County-scale
coverage, corn relevance and contemporaneous archive availability still
require their own evidence.

On the three tiles used by the registered county audit, an independent
HEAD check pinned all 18 COG identities. Every early-window object reports
June 18, 2022 as its last modification date. All nine late-window objects
report July 16, with the latest at 01:39:03 UTC. The corresponding late
STAC records report creation on July 14. Use July 15 for observation-date
qualification only. For an operational as-of study, require current
archive version evidence before the chosen cutoff for every paired
input, and use an earlier composite or a later decision time if needed.
The object date is separate evidence from a public access log. The
local availability receipt is
`private/modis-source-audit/county-asset-availability.json`.

The cross-year screen fixed day 145 and day 177 Terra composites and
three identical tiles in 2021, 2023 and 2024 before checking their HEAD
metadata. July 19 00:00 UTC was selected after seeing the delayed 2022
archive delivery and before the cross-year check. At July 19
00:00 UTC, 0 of 18 archive objects cleared the timing screen in 2021,
9 of 18 in 2023, and 18 of 18 in 2024. The latest object dates were
2022-04-04 10:33:52 UTC, 2023-07-21 10:23:41 UTC, and
2024-07-14 10:14:37 UTC, respectively. The recorded 2022 objects also
all clear July 19. A single operational date late enough for these three
verified 2022–2024 cohorts must fall after the July 21, 2023 delivery.
These checks cover three tiles and do not establish timing elsewhere.

NASA's catalog independently matched all six exact 2021 granules. It
reports upstream production on June 14 and July 13, 2021. One matched
NASA archive HDF object's current delivery route reported a December 30,
2021 last-modified time. Product generation, catalog insertion, and
the dates of the exact current HDF and COG assets give different timing
evidence. Keep 2021 outside the strict operational COG candidate panel
and available for a separately framed retrospective analysis.
[NASA CMR catalog documentation](https://cmr.earthdata.nasa.gov/search/site/docs/search/api.html)

## County support results

All 16 counties in the [registered one-year source audit](DATED_CROP_COUNTY_SUPPORT.md)
cleared the 70% common-pixel floor. Each window had to pass the same
native grid, observation-day and reliability checks over the buffered
county interior. The lowest county was only 0.015 percentage points above
the floor. Report the allocation by state before treating this draw as
evidence for wider geographic coverage.

| State | Counties passing | Intended cells | Common good cells | County range |
|---|---:|---:|---:|---:|
| Minnesota | 4 / 4 | 103,383 | 92,079 | 70.02–97.91% |
| Missouri | 4 / 4 | 120,092 | 112,325 | 83.85–99.94% |
| South Dakota | 4 / 4 | 195,907 | 191,570 | 95.48–99.32% |
| Wisconsin | 4 / 4 | 101,253 | 99,052 | 96.03–99.05% |

Across 520,635 intended native cells, 495,026 were good in both windows.
The full audit used 39,205,409 reserved range bytes across three native
tiles. The 18 COG ETags matched the independently read availability
headers. The saved receipt is
`private/dev-pilot/modis-county-support-v1/results.json` with SHA-256
`00d7345f4d933f85a392937993dd7eaff8247bb43a57f28c3d88fa321a17be5c`.
The outcome-blind check supports extending coverage across years and
more distinct tiles. It measures buffered county vegetation support,
and the shared grids and single year limit what the high passing rate
says about new places or growing seasons. No crop yield values were read.

The [wider registered timing preflight](DATED_CROP_PANEL_PREFLIGHT.md)
verified 120 of 120 archive headers for 48 fresh counties in eight
states and five native tiles. All 144 county-years in 2022–2024 passed
the common July 25 object-timing cutoff. All 48 county-years in 2025
had a late asset. Early-window 2025 objects report June 13 modification
and the 15 late-window objects report December 17, 2025 or January 24,
2026. This qualifies the 2022–2024 timing set for the [pixel audit](DATED_CROP_PIXEL_PANEL.md).
The date rule remains unchanged and 2025 stays excluded from that audit.
The [registered transport recovery](DATED_CROP_PIXEL_RECOVERY.md)
preserves the primary attempt and 17 completed county-year results.
It keeps the original geometry and coverage rules while improving the
HTTP connection and reuse of already verified data ranges.

The recovered pixel audit resolved all 144 county-years. The 70% common
support floor was met by 41/48 rows in 2022, 38/48 in 2023 and 43/48 in
2024, or 122/144 overall. Seven states had four or more eligible
counties in each year, spanning all five tiles. Kentucky missed that
floor in 2022. The recovery reserved 275,492,629 range bytes. Seventeen
fully resolved rows from the original attempt were reused exactly. See
the separate development label audit for the narrower predictive cohort.
[Development readout](DATED_CROP_DEVELOPMENT_RESULTS.md)

## County panel design before registration

Freeze candidate years and county masks from public geographic and
agricultural inventories before opening new outcomes. Use historical
cropland masks only if their effective dates permit them at the decision
cutoff. For each county-window persist the full intended support,
joint-dated support, rank-zero share, and QA-passing spatial distribution.
Aggregate with explicit area weights and score how much of the same
support is observed in both windows. If crop-specific support cannot be
verified separately, describe the predictor as county vegetation rather
than corn reflectance.

Use the same county-year roster for the weather-only expert and the
fusion policy, with weather-only fallback wherever imagery fails. Report
both the all-county and paired eligible estimands. A matched image swap
should preserve observation windows, regional proximity, and the
distribution of valid support. Use geographic blocks for uncertainty
and report each held-out state's effect. Reserve independently held
states and a later year before inspecting yield outcomes, and lock the
analysis once the outcome-blind support audit establishes feasible
sample size. Keep the first dated experiment focused on fusion.

## Weather source checks

The [registered county weather preflight](DATED_CROP_WEATHER_ANCHOR.md)
joined all 144 county-years in the 2022–2024 timing-ready roster to
daily EpiNOAA county averages. All rows had the 115 expected days
from April 1 through July 24. Twelve hash-pinned Parquet files used
9,590,831 bytes. These are scaled, retrospectively revised weather
values. Keep that limitation explicit in any comparison with dated
imagery. No yield labels entered this step.

A Daymet V4 R1 public point in Minnesota returned 103 consecutive
daily rows from April 1 through July 12, 2022. Each row had finite
minimum and maximum temperature, precipitation, shortwave radiation and
vapor pressure with valid units and range checks. The 4,630-byte response
is pinned by SHA-256 in `private/daymet-source-audit/public-point.json`.
This qualifies a bounded retrospective weather feed. A current Daymet
extract cannot establish what a forecaster could access on July 15, 2022.
[Daymet source and access](https://daymet.ornl.gov/web_services.html)

An independent NOAA HRRR archive check established stronger timing on
one operational analysis. The public GRIB and index for July 12, 2022
at 18 UTC report object last-modified times at 18:51 UTC that day. A
1,276,995-byte ETag-verified range from the GRIB decoded as a full
1,059 × 1,799 grid of 2 m temperature with initialization and valid
times both at 18 UTC. The test point decoded to 299.401 K. This
qualifies one weather field and issuance, with no evidence yet for
the full seasonal panel. The local receipts are in
`private/hrrr-source-audit`.
[NOAA model](https://rapidrefresh.noaa.gov/hrrr/)
· [Public HRRR archive](https://registry.opendata.aws/noaa-hrrr-pds/)

The corresponding University of Utah Zarr chunk reported modification at
19:43 UTC on July 12. Its coordinates match the GRIB grid at the public
reference point. The decoded 299.5 K equals the GRIB value rounded to the
Zarr archive's float16 representation. The native chunk was 16,681 bytes
and the check used 23,806 bytes including axis and array metadata. This
gives a substantially cheaper extraction candidate. Check required fields
and each issuance's source dates before choosing the weather panel.
[University of Utah archive format](https://mesowest.utah.edu/html/hrrr/zarr_documentation/)

A five-index NOAA source probe on the same date found 2 m temperature,
dewpoint and humidity along with surface shortwave flux and precipitation
rate. The six-hour forecasts carried both zero-to-six-hour and the
overlapping five-to-six-hour precipitation accumulations. A seasonal
extractor must select one nonoverlapping convention and check both
initialization and valid time. The metadata probe did not decode those
additional atmospheric variables.
