# Three-year dated crop pixel audit

Use the successful 2022–2024 timing set and all 48 public Census counties
per year from the frozen header preflight. The independent 2025 header
result stays in its original report. Every county-year remains in the
denominator. This is source qualification without yield labels.

- Read the full 1 km buffered county interiors on the 250 m sinusoidal
  native MODIS grid. At each source tile validate the recorded COG size,
  ETag, layer identity, grid, composite interval, and pixel-level day.
  All object versions must have passed the July 25 timing gate.
  Require complete NDVI, reliability and observation-day data, reliability
  equal to zero and NDVI in [−0.2, 1]. Preserve the previous 70% threshold
  and use identical same-cell common support in both windows.
- Record each window's good and joint counts, date span, common support
  and valid spatial block counts, with tile-level intended and good area.
  For eligible rows export scaled county-vegetation features separately
  from acquisition quality. Summarize the common-cell early NDVI, late
  NDVI and within-cell difference using population mean and standard
  deviation and the 10th, 50th and 90th percentiles. No crop mask enters
  this audit. These features describe county vegetation.
- Reserve at most 160 MiB of archive ranges per year, independently
  enforced before reading. Preserve completed rows and count exhausted
  or failed observations explicitly. One retry is allowed for a GDAL
  transport error within the same byte budget. Assign no substitute
  counties, years or assets. Use six or more passing states with at
  least four complete counties per state and year, on at least five
  native tiles, as the feasibility gate for an enlarged study.
- Final study role assignments, crop and weather label joins, fitting
  and inference require a separate lock. Keep the weather-only fallback
  and a matched geographic image negative control in later development.
