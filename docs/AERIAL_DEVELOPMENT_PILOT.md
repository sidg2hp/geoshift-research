# Retrospective aerial housing development pilot

Use the archived 2021–2023 IGN mosaic to ask whether visual summaries have
predictive value beyond the existing tabular anchor in a held-out commune.
Reuse the 48 already-audited development sales of the composite study.
This avoids new transaction discovery. The 48 were selected before imagery
outcomes. Use all 48 as the frozen cohort and ignore their Sentinel results.

## Acquisition and support

Use the public 2 km EPSG:2154 lattice at 4 m per pixel. Request raster and
date attributes for the entire public cells intersecting fixed 128 m
square chips. Process the parcel locations only locally. Pin the request
parameters, raster and graph hashes, date upper bound and registration.
Use the official named 2021–2023 raster and its declared paired graph.
Return no eligible chip unless every involved tile has a count-complete,
nonnull, archive-consistent graph date and the latest of those dates is
strictly before the valuation cutoff. Require at least 99% valid RGB pixels after rejecting transparent, black
and saturated white pixels. Exclude invalid samples and any gradient with
an invalid endpoint from the image summaries. Assemble across
cell boundaries on the same lattice. Never send parcel positions or chip
extents to the provider. Do not date a row using a department edition
alone.

This is a coarse, conservative archive-vintage rule. It does not prove
pixel-level flight lineage or historical public availability of the exact
rendered bytes. Use it only for retrospective development. Conduct
independent whole-footprint provenance review before relying on the aerial
benchmark for confirmatory work.

Freeze codes and the exact cell roster before dispatch. Use up to 64 MiB
in raster and graph response reservations, one 1.5 MiB raster and one
256 KiB metadata request per cell, at most two concurrent requests and an
outer 1,800-second timeout. Keep checkpointed tiles and safe aggregate
counts. A source failure leaves affected rows unevaluated. No tile
replacement or later-vintage fallback.

## Predictive check

Leave out one entire development commune at a time. Require at least 12
dated, valid chips over at least four public 2 km cells in each commune
before scoring, with all 48 eligibility decisions resolved. Compare
frozen 120-tree CatBoost on structural and geographic features with
the same learner plus 16 fixed image summaries. The summaries are RGB
means and standard deviations in the inner 64 m and outer ring, and
mean/std of luma differences along two axes for the 128 m window. Pixel
values are rendered RGB. Do not interpret them as physical reflectance.

Build a placebo before fitting using a single within-city assignment that
permutes image features among eligible sales. Constrain donor distance to
at least 200 m, same latest acquisition year, with preference for nearby
donors and similar sale date. Use the same permutation in fit and score
rows and the same model budget. If the complete placebo assignment fails,
report the structural and visual scores descriptively and leave the
placebo-dependent conclusion open. Compare on identical matched rows,
report each held-out commune and macro log MAE, and show an all-cohort
tabular fallback separately. No hyperparameter adaptation, routing,
confirmatory labels, geographic population inference, or artifact release.
