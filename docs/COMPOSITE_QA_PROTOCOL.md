# Pre-sale composite feasibility

The initial policy below was developed and tested offline. The
[paired development comparison](COMPOSITE_COVERAGE_PREREGISTRATION.md)
registers its acquisition-only implementation on a fresh cohort. The previous
pilots, diagnostic, and benchmark keep their original acquisition rules.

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
  scene for any duplicated day (scene ID tie-break).
- Require at least two fully valid observations for a pixel's spatial support
  and two clear observations for its median per band, both over identical
  four-band scene vectors. Use existing v1 class mask and frozen overall
  validity and clear thresholds. Unsupported pixels remain masked. If the
  composite fails, record no composite; no fallback to newest scene, raw
  nodata, interpolation or filled pixels. The independent single-scene arm
  reports v1 outcome from the newest eligible scene in the same observed pool.
- Acquisition-only comparison: use a fresh, audited, disjoint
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

## Radiometric calibration acceptance procedure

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

### Offshore reference result (25 December 2026 IST)

The 64 × 64 open-water reference chip crossed the acquisition swath edge west
of Ushant (48.419485° N, 5.171378° W). The 10 m window starts at column 8297,
row 2967 in EPSG:32629. Selection from 61 offshore swath-edge windows used only
SAFE pixels and favored examples with nodata, negative and near-zero reflectance.

- **Provenance.** The [Earth Search item](https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/S2B_T29UQP_20250710T113321_L2A)
  and Copernicus catalogue record `7ca65346-e185-4b11-8e6d-5dbde130a01d`
  identify the same Sentinel-2B SAFE product and processing baseline 05.11.
  The source JP2 files and SAFE product and granule XML matched the
  [upstream SAFE manifest](https://sentinel-s2-l2a.s3.eu-central-1.amazonaws.com/products/2025/7/10/S2B_MSIL2A_20250710T113319_N0511_R080_T29UQP_20250710T133950/manifest.safe)
  by SHA3-256. The COG window reads used objects with stable ETags and sizes
  before and after each read. The full SCL COG also matched its STAC checksum.
  The four optical COGs were checked by range reads.
- **Reflectance and nodata.** B02, B03, B04 and B08 had identical digital
  numbers and nodata masks on all 4,096 pixels per band. Each band had 3,002
  valid pixels and 1,094 nodata pixels. SAFE `(DN - 1000) / 10000` and COG
  `DN × 0.0001 - 0.1` gave zero physical residual at the native quantization
  when evaluated exactly. This included 18 negative values across B02 and B08
  and 310 B08 values within ±0.001, including one exactly zero.
- **Registration.** All optical assets shared the SAFE 10 m grid. The two
  20 m SCL windows matched exactly. The COG nearest-neighbor reprojection
  matched independent SAFE source-pixel indexing at all 4,096 optical pixel
  centers, yielding 3,002 water and 1,094 nodata pixels.
- **Runtime precision.** The existing float32 conversion placed the one
  exact-zero B08 value at approximately −7.45 × 10⁻⁹. Its maximum error over
  all valid band values was 1.04 × 10⁻⁸. Preserve exact zero in the composite
  adapter with higher-precision scaling before casting to float32.

The pass applies to the provider conversion and grid for this reference chip.
The new adapter in `geoshift.composite_adapter` validates COG scaling against
SAFE metadata and evaluates the signed integer numerator before dividing by
the quantification value. The adapter preserved the exact-zero NIR sample
when checked on the same reference chip. The original pilot retains its
float32 path. This reference does not establish historical public availability
or cross-date composite behavior.

## Paired coverage result (25 December 2026 IST)

The comparison was registered at 11:00 IST before the mutation audit or
property imagery requests. All 48 frozen sale keys passed that metadata
audit. Exact sale and parcel identities were disjoint from the 144 earlier
development records. The single imagery invocation stopped at 11:55 IST
when the next asset range would exceed the 384 MiB cap.

| Commune | Audited | Dispatched | Pairs resolved | Both pass | Single only | Composite only | Neither passes | Pair censored |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bordeaux | 16 | 10 | 9 | 0 | 2 | 0 | 7 | 7 |
| Nantes | 16 | 9 | 9 | 0 | 0 | 0 | 9 | 7 |
| Toulouse | 16 | 9 | 9 | 1 | 2 | 0 | 6 | 7 |
| Total | 48 | 28 | 27 | 1 | 4 | 0 | 22 | 21 |

On the 27 resolved pairs, 5 passed with the newest single scene (18.52%) and
1 passed with the composite (3.70%), a composite-minus-single difference of
−14.81 percentage points. The composite recovered none of the 22 resolved
single-scene failures. Across all 48 audited rows, the single-scene arm
recorded 5 accepted, 23 rejected, and 20 censored. The composite arm recorded
1 accepted, 26 rejected, and 21 censored. One of the censored pairs had a
known single-scene QA rejection and an unresolved composite. The other 20
censored pairs were never dispatched.

The run reserved 402,214,132 asset-range bytes and budgeted 22,772,746 bytes
for catalog and product metadata over 3,106.45 seconds. It started 83 scene
reads and completed 82. Started reads spanned 69 UTC sensing dates, with
at most three reads sharing a date. Every observed arm rejection was at
the fixed QA threshold.

The observed coverage difference describes the resolved pairs. The cohort
comparison is incomplete because of right-censoring, and its order was
stratified by quarter. The experiment measured retrospective coverage under
one common 90-day pool. No model was fitted and historical availability was
outside the endpoint.

The [continuation and diagnostics](COMPOSITE_COVERAGE_DIAGNOSTICS.md#completed-48-sale-cohort)
resolve all 21 pairs censored in this original invocation.
