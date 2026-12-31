# Independent geographic replication of the 2025 imagery attribution result

## Question and custody

Does the aligned-image Ridge model again lose to both controls under
verified operational inputs in states with no prior GeoShift crop
modeling or scoring? Test July 25, 2025 at 00:00 UTC. This is an
independent geographic replication in the same season. The existing
2025 results fix the hypotheses and cannot enter fitting, calibration,
threshold selection, or donor selection. Freeze this design locally
before inspecting any new target imagery or outcomes.

Exclude all states used in the CropNet pilot, dated source experiments
and fresh target cohorts. Exclude Indiana, Kansas, Kentucky and
Michigan through every extraction, fit and outcome request. Candidate
states are AZ, CA, CT, DE, FL, ID, ME, MD, MA, MT, NV, NH, NJ, NM, OK,
OR, RI, UT, VT, WA, WV and WY. Here untouched means absent from earlier
county-level crop modeling or outcome scoring. Pre-period geographic
and production feasibility checks are permitted, and do not make
target labels available.

## Roster and historical input

The existing CropNet snapshot contains at least three numeric
2017–2021 yields in only six unused states. Three of those states
have just three qualifying counties each, below the five-observed
county floor. Keep that floor. Use the July 7, 2025 Cornell eCommons
USCrop release (handle 1813/117262, combined_dataset_weekly.npz,
bitstream 8ada318e-3356-40d5-be29-2f02f7c8eb52) for both source and
target counties. Pin its checksums, schema, release and extraction
code. Read only raw observed corn grain yield in bu/acre for
2017–2020 and require three distinct numeric annual observations
per county for a median. Treat synthetic, filled, suppression-coded,
or undocumented yield values as missing. If the archive cannot
establish this distinction, stop at source qualification. Do not
substitute sources under this registration. This harmonized history
changes both source vintage and the median's year window relative to
the original study. The replication retains the functional anchor
and matched-placebo design.

Among qualified target counties, use the existing deterministic
county hash order, 45 km minimum within-state representative-point
separation and 18-county cap. Keep every candidate state with at least
eight selected counties and with at least three potentially matchable
counties in a maximum-cardinality partial permutation using the
registered distance and median-yield calipers, before weather or
imagery QA. Require at least six such states and at least 30
potential matches. Freeze the exact selected keys and state roster
before querying new imagery, weather or outcomes. If the roster
floor fails, report the outcome-free feasibility result and stop.
No county or state replacements after lock. Use the July 2025 USCrop
edition as the historical source available at the 2025 origin.
[USCrop archive and publication date](https://ecommons.cornell.edu/entities/publication/867a510e-9a59-4466-9f56-1a3a432b200e)

## Fixed inputs, QA and fitting

Keep the 108 previously frozen source counties in IA, MN, MO, OH,
SD and WI and their 2022–2023 outcomes released before July 25, 2024.
Reapply the 40 km source polygon embargo against every frozen target.
Fit standard-scaled Ridge with alpha 10 to observed yield minus the
pre-period median. Use the verified operational HRRR schedule and
monthly summaries from the day-161 study. Preserve the separate
nClimGrid April–July retrospective sensitivity and its common observed
denominator. Where a median is unavailable outside matched cases, use
the median of validated source county medians as in the original.

Use the same Terra MOD13Q1 Collection 6.1 day-161/day-177 windows,
forecast-time source receipts, native sinusoidal grid, 1 km county
buffers, actual in-pixel dates, rank zero and 70% common good-pixel
support. Use the timely COG and verified NASA original-file route
from the day-161 protocol. The 48 MiB range cap per state-year
applies, with original whole-object receipts separate. Report every
planned county, archive failure, and QA disposition.

Use the identical same-state, same-year maximum-cardinality,
minimum-cost partial permutation and matching implementation. Require
50–250 km separation, common good-pixel share difference at most
0.15 and historical median difference at most 35 bu/acre. Hold
recipient history, weather and QA fixed. Swap only the 15 imagery
summaries. Fit matched recipient-only, aligned and donor models on the
same released source rows with the same regularization. Report the
history-and-weather anchor, the all-eligible always-fuse policy and
Mao with source-held-state forecasts if its source floor passes.
All outcomes enter the all-observed policy denominator with the
registered anchor fallback. Primary attribution uses identical
observed and matched recipients across arms.

## Gates and inference

Before opening any target outcome, require 40 matched released source
rows in at least four states and 30 target matches with at least six
states contributing at least three matches. Freeze input versions,
donor keys, predictions, exact survey object inventory for the
October 17, 2026 immutable NASS mirror edition, and scorer hashes
before 2025 yield retrieval. Geographic disjointness and exact
target key restrictions must be checked again at scoring. The
original reserves confer no observations or data access. No thresholds
change after inspecting target inputs, attrition or outcomes.

After the join, require 30 matched observed outcomes, at least six
states with at least three observed matches each, and five observed
outcomes per registered state in the all-observed analysis. If
either support stage fails, report the registered failure and stop
the applicable scoring. Report equal-state MAE and paired differences
with 2,000 within-state county draws, seed 731, conditioning on these
states. Report county and state counts and both weather tracks.

Define a penalty as aligned MAE minus control MAE. The failure
replicates only if both operational penalties are at least 0.50
bu/acre and both conditional 95% lower endpoints exceed zero.
Both gains of at least 0.50 with upper endpoints below zero would
contradict the original direction. Report mixed and imprecise results
without a directional replication claim. Keep this study separate
from the 2025 discovery result and make no population-wide claim.

[Original day-161 protocol](PIVOT_2025_ALTERNATIVE_WINDOW_PREREGISTRATION.md)
