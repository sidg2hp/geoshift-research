# Preregistration for forecast-time imagery value under geographic shift

## Population and custody

Fit on the frozen 108-county source roster in Iowa, Minnesota, Missouri,
Ohio, South Dakota and Wisconsin, using eligible 2022–2023 training
yields released before the first 2024 cutoff. Keep the same fitted
models for the 2024 and 2025 target forecasts. Exclude any source
county whose buffered polygon is within 40 km of any target county.
Indiana, Kansas, Kentucky and Michigan are outside all county
extractions, model inputs, label requests and scores.

Freeze the union of the 58- and 62-county earlier target rosters
without modifying their county keys or historic selection thresholds.
The ten target states are Alabama, Colorado, Georgia, Louisiana,
Mississippi, New York, North Carolina, South Carolina, Texas and
Virginia. Cross the resulting 120 counties with 2024 and 2025. The
2024 outcomes were previously exposed in these counties. Treat that
season as a development replay and the 2025 season as the independent
temporal replication in geography disjoint from model fitting.
Keep all 2025 yields closed until the support and prediction locks.
No 2024 target labels enter source fits or match selection. The
design supports inference for these fixed cohorts. It confers no
access to the original reserve.

## Forecast-time and retrospective inputs

Fix July 25 at 00:00 UTC as the origin in both target seasons.
Use the NOAA operational HRRR CONUS surface analyses from the 00 UTC
cycle on days 1, 8, 15 and 22 of April, May, June and July in each of
2022–2025. Use only the 2 m air temperature and 2 m dew point fields.
Sample each on the native grid at the representative point of each
1 km buffered county. Check GRIB analysis/reference/valid time, grid,
units and physical plausibility. Use the four values' averages per
month for the eight weather predictors. These are scheduled analysis
snapshots of heat and moisture. They are neither daily averages nor
rainfall totals.

Require the public operational archive GRIB object and its index to
have provider Last-Modified timestamps from model initialization
through the next 12 hours UTC, strictly before the season origin for
every field. Validate conditional byte ranges against the pinned
ETag, object length and Content-Range. Save checksums for the index
and the decoded messages and retain row-level provenance. A timestamped
valid time without matching archive evidence is insufficient. No
replacement dates or retrospective weather substitutions are allowed
in the as-issued track. Exclude missing-weather rows from the imagery
attribution comparison with a recorded reason, report them in every
coverage denominator, and use historical yield alone as the fallback
in an explicitly reported all-observed prediction analysis.

Use the earlier 2017–2021 county yield median from the immutable
February 2024 CropNet archive, with at least three numeric values.
This archive must be available before both target origins. Calibrate
the historic yield level using only source outcomes available at
the first target origin. Verify image asset archive timestamps strictly
before each season's July 25 cutoff. Keep Terra composites on days
145 and 177, Collection 6.1, native grid, actual in-pixel dates,
1 km county buffers, rank-zero QA and 70% common support. Preserve
and report archive failures, QA attrition, transport bytes and
coverage for all planned rows. A valid acquisition date alone does
not establish archived availability.

Use the existing nClimGrid product through July 24 for a separately
labeled retrospective weather sensitivity. Keep the same geography,
origins, labels and Terra QA. Restrict the direct track comparison
to a common observed denominator with both weather tracks, and
report the operational track on its own denominator as primary.
The weather products differ in spatial and temporal aggregation,
so this sensitivity compares two input tracks and does not isolate
the effect of revision latency.

## Image attribution and matched placebo

Match independently within each source or target state-year after
availability checks and the source embargo. Require both counties
to have verified weather, a historic anchor and eligible imagery.
Donors must be other counties 50–250 km away on buffered county
representative points. Require absolute differences of at most
0.15 for common good-pixel share and at most 35 bu/acre for the
pre-period yield median. First maximize the number of counties in a
one-to-one partial permutation, then minimize distance in meters
plus 100,000 times the absolute support-share difference plus 1,000
times the historic-yield difference. Resolve ties with the sorted
county key order and SciPy's assignment implementation. Keep the
recipient weather, historic yield and QA fixed. Swap the 15 imagery
summaries only. Freeze donor maps before opening any 2025 outcomes.
For train and test, use identical matched recipients in both
imagery arms. Keep unmatched cases on the common anchor when scoring
the all-observed policy.

Use a standardized Ridge with alpha 10 to predict deviations from the
historical yield median using the as-issued weather summaries.
For the matched attribution models, fit matched-source Ridge of
alpha 10 on the same deviation target and recipient anchor, weather and
QA, either without imagery, with aligned imagery, or with matched
donor imagery. Fill missing historical medians for anchor-only or
weather-only fallback by the median of the frozen pre-period source
medians. Use deterministic preprocessing shared across arms. Include
an all-eligible image head with the same recipe as a secondary
always-fuse policy, plus the earlier two-expert loss-weighted Mao
adaptation trained on source-held-state predictions if support allows.
The primary contrasts are aligned minus recipient-only gain and
aligned minus matched-shuffle gain, reported as positive reductions
in absolute error.

## Readout and start gate

Score paired absolute-error differences with equal state weight within
each year. Report equal-year summaries as secondary, annual state
counts, aligned versus shuffled and recipient-only controls, fixed
anchor/fallback results, and all planned availability counts. Use
2,000 county-clustered paired bootstrap draws within each state with
seed 731, retaining a sampled county across both years where present.
Intervals condition on the frozen states. For each season require at
least 30 observed matched rows across at least six states with at
least three matched observations each; require at least five
observed outcomes in every state for the all-observed policy.
Prior to fetching 2025 labels require at least 30 matches across
at least six states with three each even under full outcome coverage.
Require at least 40 matched source training rows across four states.
Report scope and stop primary inference if a gate fails. No replacement
states, cutoffs or match-rule relaxation in this registration.

A provisional replication signal requires both 2025 paired gains to be
at least 0.50 bu/acre, both conditional 95% interval lower endpoints
above zero, and positive 2024 point estimates for both contrasts.
Use the same predetermined models and matching rules in both years.
The thresholds are practical targets, with no prospective power
guarantee. No cross-year fitting on target outcomes or claim of
pre-acquisition savings from policies using acquired imagery.

Start with a label-free source audit. Validate the operational HRRR
archive for all 64 scheduled cycles and both required fields. Verify
Terra archive metadata for the frozen panel and compile a provenance
ledger. Begin imagery matchability using existing verified 2022–2024
pixel receipts and newly audited 2025 snapshots. Allow at most 320
MiB of weather-message ranges for the full panel and 48 MiB of
new raster ranges per state-year. Before 2025 scoring, bind the exact
county-object identities of the annual USDA corn grain survey in the
October 17, 2026 archived county-yield mirror edition already used
in earlier runs, plus model code, acquisition receipts and predictions.
Report absent or suppressed values without substitution. Start-stage
artifacts contain no target outcomes.

[NOAA operational HRRR](https://rapidrefresh.noaa.gov/hrrr/)
· [HRRR archive registry](https://registry.opendata.aws/noaa-hrrr-pds/)
· [NOAA nClimGrid Daily](https://www.ncei.noaa.gov/products/land-based-station/nclimgrid-daily)
· [USDA county production survey](https://www.nass.usda.gov/Surveys/Guide_to_NASS_Surveys/County_Agricultural_Production/)
