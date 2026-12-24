# Prospective pre-sale composite feasibility (offline prototype only)

This is a new acquisition policy candidate, not a change to either completed
pilot, the disjoint QA diagnostic, or any benchmark. No new property data,
training, score, or acceptance improvement was measured.

- Fix a 90-day retrospective sensing window, from UTC t0 minus 90 days
  inclusive up to the unchanged full UTC-day embargo before t0, exclusive.
  Apply the already-frozen v1 sensing-time rule as a second check. Sensing
  time does **not** establish historical availability; only original archived
  release metadata can support that claim. Do not use any post-t0 image,
  label, outcome-based selection or future-filled pixel.
- Keep original pinned collection, required assets, footprint and catalog
  eligibility. Deduplicate exact scene IDs, fail on conflicting provenance,
  order by descending UTC sensing timestamp then ascending scene ID, cap
  at three before looking at pixels. No fetching a fourth scene or
  success-dependent date-window widening. Pin raw receipts and immutable
  roster before requests.
- Candidate inputs must have identical metric CRS, affine grid, dimensions,
  four band identities/order, and valid per-asset scale and offset converted
  to one verified physical reflectance unit, with common per-scene band
  validity and fixed nearest-neighbor SCL mapping. Fail closed on deviations.
  The synthetic array fixture cannot prove real provider calibration or
  cross-date radiometric comparability. Before real use, validate those
  assumptions on non-property reference inputs and reject unresolved CRS,
  grid, harmonization, metadata-vintage or nodata issues. The same acquisition
  day cannot count twice toward pixel support; pin the most recent eligible
  scene for any duplicated day (scene ID tie-break). This is enforced in the offline selector, not wired to a real-source
  adapter.
- Require at least two fully valid observations for a pixel's spatial support
  and two clear observations for its median per band, both over identical
  four-band scene vectors. Use existing v1 class mask and frozen overall
  validity and clear thresholds. Unsupported pixels remain masked. If the
  composite fails, record no composite; no fallback to newest scene, raw
  nodata, interpolation or filled pixels. The independent single-scene arm
  reports v1 outcome from the newest eligible scene in the same observed pool.
- Future acquisition-only head-to-head: use a fresh, audited, disjoint
  development roster, capped at 48 sale keys and 3 unique eligible
  scene reads per key shared across arms. One invocation, 3,600 seconds,
  384 MiB asset range and 64 MiB catalog caps; run no alternate fetch on
  censoring. Separate success, rejection and right-censoring. Compare paired
  feasibility on the same keys and observed pool, and report bytes/time and
  clustering as diagnostics. This comparison isolates compositing within a
  common 90-day pool; do not equate the single-scene arm to results of prior
  v1 180-day retrieval. Do not fit a model or claim market or efficacy gains.

## What can establish historical availability

Treat sensing eligibility and operational availability as separate claims.
The full-day embargo limits sensing time. For availability at the decision
instant, require independently authenticated archival evidence that each
required **exact asset version** was publicly retrievable strictly before
00:00 UTC on t0. Bind provider asset identity (not just the product or item)
to a cryptographic content digest and a timestamped public-access observation.
An authenticated public archival observation can bound first access from above;
it need not certify the actual first publication time. Unknown, undated,
unverified, replaced, or version-mismatched assets cannot support a historical
availability claim. The synthetic predicate checks fields only; a caller
cannot make arbitrary evidence truthful by giving it the expected type.

[OGC STAC](https://docs.ogc.org/cs/25-004/25-004.html) distinguishes sensing
timestamps and metadata/data creation or update. The
[STAC timestamps extension](https://github.com/stac-extensions/timestamps)
defines publication fields, but item-metadata publication is not proof that
every linked asset was accessible. [Copernicus processing documentation](https://sentiwiki.copernicus.eu/web/s2-processing)
describes retrospective Collection 1 reprocessing; the [CDSE announcement](https://dataspace.copernicus.eu/news/2024-9-2-sentinel-2-collection-1-products-availability)
is collection-level. Even an official publication date for the exact
upstream product does not establish availability of the downstream object:
[Earth Search documents its Sentinel-2 COG collection](https://github.com/Element84/earth-search/blob/main/docs/collections/sentinel-2-l2a.md)
as a derived representation. No such archival evidence was collected or
claimed for the completed pilots or this offline protocol.

## Production calibration acceptance test (not run)

Use a public, non-property reference chip where the exact Earth Search COG
and corresponding upstream SAFE product/version can be identified. Under
[ESA Level-2A conventions](https://sentiwiki.copernicus.eu/web/s2-products#Level-2A-Products),
zero source DN represents nodata, and legitimate surface reflectance can be
negative. Compare the SAFE-derived physical values
`(SAFE_DN + BOA_ADD_OFFSET) / QUANTIFICATION_VALUE` against COG-derived
`COG_DN * scale + offset` after independently masking provider-specific nodata.
Check near-zero and negative pixels with tolerance derived from the documented
quantization of both representations; never apply the SAFE offset again to a
COG where it is already represented. Require matched band identities, matching
10 m optical grid registration and categorical nearest-neighbor 20 m SCL
alignment with preserved nodata. Missing exact version provenance, ambiguous
scaling, sign changes, or unexplained residuals fail closed. The offline array
fixture is not evidence that this provider-specific acceptance test passes.
