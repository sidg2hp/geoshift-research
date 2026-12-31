# Paired development imagery coverage preregistration

Freeze this comparison before new metadata audit or image requests. The
endpoint is fixed chip QA coverage under retrospective sensing eligibility.

- Roster: 2024 Nantes, Toulouse and Bordeaux development communes only, from
  the previously pinned local DVF snapshots. Exclude all 96 expanded-pilot
  and 48 prior diagnostic sale and parcel keys, including any earlier
  diagnostic roster member without an image. Sample up to four per
  commune-quarter using SHA-256 of the sale key prefixed by
  `geoshift-composite-roster-v1:`; interleave by slot, quarter, then commune.
  Freeze the roster and exclusion digest. Audit exact whole-resource mutation
  identity and house/parcel cardinality using at most 48 price-free queries
  in one bounded audit (900-second outer cap). Keep any quarantines separate.
  No refill; an unfinished audit prevents imagery dispatch.
- Both arms use the same complete catalog search for the inclusive 90-day
  trailing window, the full UTC-day embargo before retrospective sale-minus-7
  cutoff, the existing red/SCL footprint guards, Collection 1 L2A assets, and
  the original deterministic timestamp-descending / scene-ID-ascending order.
  Use only the first three distinct UTC sensing days. Freeze exact selected
  items before any COG reads for the sale; ordinary raster QA cannot alter the
  selected roster. Preserve the fetched catalog pages privately.
- Verify each asset against its COG-native CRS, shape, transform, band identity,
  nodata, type and scaling. Use the exact product XML named in the selected
  item to check SAFE product ID, processing baseline, quantification, offset
  and band mapping. Check its STAC checksum. Pin COG reads to strong ETags and
  check range offsets and object sizes. Require a common native optical
  chip grid across the scenes, exact SCL co-registration at 20 m, and
  nearest-neighbor SCL mapping. Scale in physical units once, preserving
  native zero reflectance and masking digital nodata before scaling.
- Single scene uses the newest selected scene and the existing 93% spatial
  validity and 60% clear support thresholds. Composite uses all selected
  scenes on the same grid. A spatially supported pixel requires two valid
  four-band observations with SCL present. A clear pixel needs two clear
  observations for a bandwise median using the same scene vectors across all
  bands. The same overall QA thresholds apply. No scene substitution, QA
  relaxation, interpolation or fallback to a single-scene chip. No-data and
  insufficient scenes are observed rejections, as are proven metadata/grid or
  QA incompatibilities. An unknown result from interrupted reads or provider
  failures is censored; preserve a known single-scene outcome if a later scene
  fails. Stop after the first unresolved provider or transport failure.
- One imagery invocation, at most 3,600 seconds, 384 MiB in reserved range
  bytes, and 64 MiB in catalog and product metadata responses combined.
  No restart or alternate fetch after censorship. Save private atomic records
  before dispatch and after each known outcome. Report planned, audited,
  dispatched, rejected, accepted and censored counts by commune and aggregate.
  The main comparison is the 2 × 2 paired count and coverage difference among
  rows with both arms resolved; also report each arm's counts on the audited
  denominator and acquisition-day reuse. Report bandwidth and elapsed time.
  Do not treat repeat dates as independent or fit any models.
