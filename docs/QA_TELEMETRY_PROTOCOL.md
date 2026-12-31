# Prospective development QA diagnostics v1

The two completed cohorts and their gates are immutable. Their manifest stores
terminal QA rejection but not the rejecting stage, so do not infer the
decomposition or fetch the same sale windows again just to backfill diagnostics.

For a separately predeclared, newly audited development cohort, a private
rejection can carry the following coarse fields: diagnostic version, rejecting
stage (red/SCL upper bound or full-band intersection), and booleans for spatial
validity and clear-pixel failure. These flags overlap: one rejection may fail
both thresholds. No extra requests, changed fallback, richer scene metadata,
threshold, or change in feature selection is authorized by instrumentation.
Legacy missing diagnostics mean unknown, not zero. Retain denominators per city:
all attempts, terminal QA rejections, and QA rejections with diagnostics. Future
aggregate reporting should distinguish the two stages and show both the separate
and joint flags; do not use sensitive row metadata or report tiny cells publicly.
The first-48 and expanded-96 results are not retroactively reclassified.
