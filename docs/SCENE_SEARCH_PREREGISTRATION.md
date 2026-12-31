# Development feasibility of bounded scene search

A receipt reanalysis motivated this separate policy. The 21 fully observed
continuation sales had no passing newest scene. Eight had a first passing
scene at rank two and another two at rank three. These 21 exploratory rows
are excluded from the prospective comparison. The question is whether
bounded search yields enough eligible imagery across development communes to
justify a matched predictive benchmark.

- Freeze up to 24 previously untouched 2024 sales, two per each of the 12
  commune-quarter strata. Use the same frozen DVF snapshots and exclude all
  192 previously frozen exact sale/parcel keys. Use a separate salted hash
  and the same slot/quarter/commune interleaving. Complete up to 24
  price-free whole-mutation audits. No refill.
- Both policies draw from the same pinned 90-day Earth Search candidate pool,
  sale-minus-seven cutoff and full UTC-day embargo. The comparator checks
  only the newest eligible scene. The challenger checks at most three
  distinct-day scenes in the original order and takes the first scene to
  pass full QA. This changes scene selection and dispenses with compositing
  for this experiment. It provides no test of statistical image usefulness.
- For each candidate, validate its catalog and product metadata and check red
  and SCL first. Their spatial and clear masks are upper bounds on full
  reflectance support. Skip the remaining bands only if that bound rules out
  a pass under the original 93% spatial and 60% clear criteria. A passing
  upper bound still requires the original calibrated four-band validation
  and QA. Do not change thresholds, add a fourth acquisition, or widen
  the window. Abort and preserve known decisions on source/transport failure.
- Use a single invocation with 192 MiB reserved asset bytes, 32 MiB
  additional catalog and product metadata, and 3,600 seconds. Preserve
  candidate and byte receipts privately. Report audit exclusions, paired
  coverage, winning rank, bytes and censoring. For continuation to the
  scaled predictive pilot, require complete paired outcomes, at least four
  challenger passes and three occupied 2 km cells in each commune. This
  floor is a planning rule for the next acquisition, not a power calculation
  or an inferential threshold. Any revised acquisition policy or use of
  aerial imagery requires a distinct prospective comparison.
