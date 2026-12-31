# Bounded recovery for the three-year MODIS pixel audit

The original audit began resolving counties in each year, but repeated
connections timed out on the public archive's IPv6 route. Direct IPv4
HEAD and range tests authenticated one affected TIFF against the same
exact ETag and byte range. A bounded persistent-connection probe then
resolved one of the early 2024 failures at 99.802% common good pixels.
The original outcome remains recorded as a transport failure.

Preserve the original attempt and its range counters. Freeze all copied
result files by hash after stopping the three original invocations. Reuse
every previously resolved row. Run only unattempted and transport-failed
county-years, with the original bytes, grids, county masks, QA, 70% floor,
dates, features and gate. Keep the successful public probe out of the
recovery summaries unless reproduced through the recovery.

Use a persistent certificate-verified IPv4 connection to the same
archive origin and a bounded cache of authenticated range data. GDAL
HEAD receives the already verified object receipt. Fetch every uncached
data range with the pinned ETag. Validate the exact length, Content-Range
and ETag before returning data. Reserve a separate 160 MiB per year for
the recovery. The original attempt remains bounded by its original budget,
including any uncheckpointed in-flight ranges. Record unresolved rows
if the new transport or cap stalls. No outcomes enter this recovery.
