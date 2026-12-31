# Preregistration proposal for a cheaper paired coverage experiment

Status is proposed. No roster is frozen and no source requests are authorized
by this document. The primary goal is to reduce range bandwidth while
preserving the fixed paired coverage decision on a fresh development cohort.

## Frozen cohort and candidate policy

Use up to 24 eligible 2024 development sales from the pinned DVF snapshots,
two per Bordeaux/Nantes/Toulouse commune-quarter. Exclude the exact sale and
parcel keys of all 192 previously frozen rows, including censored and
quarantined members of those rosters. Rank with SHA-256 prefixed by
`geoshift-composite-early-screen-v1:` and interleave slot, quarter, and commune.
Before any imagery requests, freeze the exact roster and hash the exclusions,
source snapshots and implementation. Verify an independent price-free
whole-mutation audit for every retained sale under a 24-query, 900-second cap.
No replenishment.

Keep the original shared 90-day candidate pool, sale-minus-seven cutoff and
full UTC embargo, native footprint guards, three distinct sensing days,
newest single scene, calibrated common optical grid, and the original
per-pixel and overall QA criteria. Use the audited provider radiometry and
nodata rules.

## Decision-equivalent screening

Read the newest red and SCL windows first. The red-valid/SCL-present mask is a
superset of that scene's final all-band spatial mask. Its intersection with
the fixed clear SCL classes is a superset of its final clear mask. If either
upper-bound fraction is below 93% spatial or 60% clear respectively, that
single scene cannot pass. Otherwise verify its remaining optical bands.

For the composite, read red and SCL for all selected scenes on the same chip
grid. Count spatial and clear upper-bound scene observations separately at
each pixel. Apply the unchanged requirement of two observations, and the same
93%/60% thresholds to the resulting support fractions. A failed upper bound
rules out a passing composite. If both upper bounds pass, read the remaining
bands and apply the original composite. Reuse previously read windows between
arms. There is no quality-driven scene substitution and no success can be
declared from the upper bound alone. Keep catalog unavailability, conclusive
QA failure, known grid incompatibility and right-censoring distinguishable.

## Audit and endpoints

Before field acquisition, verify the algorithm with synthetic exact-zero,
missing-band and imperfect-overlap fixtures. Preregister six shadow rows,
one per commune-half-year selected by a separate salted hash from the frozen
roster. On those rows, read the bands that screening would omit, after
recording the screening decision and byte meter, and run the full policy on
the same cached blocks. Log paired binary QA parity, availability of both
decisions, and reserved range bytes before and after full verification. Any
observed screening-versus-full QA disagreement blocks rollout until
explained. For shadow records with transport failure, report parity as
unknown. Scope the cost comparison to the two paths on resolved shadow rows
under the shared cache.

Use one bounded imagery invocation with 192 MiB asset ranges, 32 MiB catalog
and product metadata, and 3,600 seconds. No restart or replenishment on
censorship. Aggregate total and per-band reserved bytes, raw request counts,
chip counts, red/SCL screen-out rates, the paired QA cells, censored counts
and sensing-day clustering. Report per-arm spatial and clear support and
counts of pixels with zero, one, two or three eligible observations. Record
cloud/shadow/other SCL classes and red/SCL nodata separately on the chip,
with joint support counts by scene. This distinguishes low single-scene
quality from a failure to obtain two clear observations at the same pixels.
A proposed engineering success criterion is zero known decision disagreements
and at least 25% lower reserved ranges in aggregate on fully verified shadow
rows. Report the fraction of shadow rows that could be verified.

The target is acquisition cost at fixed QA. Model accuracy, market-wide
coverage and historical public availability are outside the endpoint.
