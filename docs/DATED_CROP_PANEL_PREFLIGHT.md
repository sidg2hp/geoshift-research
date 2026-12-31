# Dated crop panel preflight

This is an outcome-blind source audit for expanding the 2022 county
qualification. It authorizes catalog and object-header access only.
The final outcome custodian, split, power calculation and analysis
lock are separate. No yield labels, new price outcomes or fitted
predictions enter this stage.

- Use six fresh Census counties from each of Indiana, Kansas, Kentucky,
  Michigan, Minnesota, Missouri, South Dakota and Wisconsin. Exclude
  the previous 16 support-audit counties. In each state start with the
  SHA-256 order of `geoshift-modis-panel-preflight-v1:<GEOID>`.
  Admit in that order with at least 55 km between projected county
  representative points in the same state. Freeze all 48 counties before
  contacting the catalog. Use the 2022 Census boundaries and a 1 km
  interior buffer. Resolve harmonized annual county keys before any
  later label join. A preflight county has no assigned outcome role.
- Test 2022–2025 with common decision cutoff July 25 00:00 UTC in each
  year, selected before these reads. The margin follows the known
  July 21 latest delivery on the previously audited 2023 tiles. Use
  MOD13Q1.061 Terra composites starting on day 145 and day 177. Archive
  access requires all three assessment bands from each contributing
  tile and time. Verify native footprint coverage, exact grid alignment
  across the two composites, strong ETag, byte length and archive
  Last-Modified strictly before the cutoff. Header dates support the
  timing of the current object version. They are distinct from access
  logs and the granule's production or observation time.
- Inspect at most 12 distinct tiles, 2 MiB per catalog search, and 288
  object HEAD requests before transient recovery. Permit one additional
  HEAD for transport timeout or HTTP 5xx, with no product substitution.
  Reuse the size and ETag of a completed matching request on resume.
  Preserve a missing, ambiguous, late or unresolved result in the original
  denominator. Map support by state, year, contributing tile, and fixed
  100 km native cells. County count and raster provenance do not establish
  crop-specific pixel quality or independent statistical replication.
- A wider pixel audit may proceed when at least six states retain
  four timing-ready counties in each of at least three common years,
  spanning at least five distinct tiles. Preserve binary reliability
  rank zero, the common-pixel denominator and the original 70% full
  county floor in the next protocol. Keep model comparison, label
  access and confirmatory role selection separate from this gate.
