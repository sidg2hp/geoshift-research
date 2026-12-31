# Outcome-blind verification of the operational archive sources

The initial protocol and its failed gates remain part of the record.
The 2024-04-15 00 UTC operational HRRR GRIB object was archived on
April 15, but its range index was updated on April 18. The first
inventory rejected the index under the 12-hour rule. No target
outcome entered the inventory check.

Run an outcome-blind weather recovery with the original 64 run keys.
Continue to require every GRIB object's provider timestamp within
12 hours of model initialization and before the relevant July 25
cutoff. Require each byte-range index to be available by that cutoff
and preserve its own provider timestamp. The index locates bytes
within the contemporaneous, ETag-pinned GRIB object. It does not
define the weather values. Validate returned range boundaries and
the decoded field, zero lead, reference time, valid time, native grid
and units, with the original transfer cap and extraction unchanged.
Report original and recovery availability separately.

For 2025 Terra, preserve the failed Planetary Computer archive gate.
Check NASA CMR only for the exact granule IDs already in the frozen
plan, with MOD13Q1 version 061 and provider LPCLOUD. Require an actual
provider Insert timestamp before July 25 and report catalog revision
timing separately. The CMR result is original publication evidence.
It does not qualify the late mirrors or establish the bytes used for
analysis. Direct source recovery needs authorized access to the
original data or a documented checksum and native-layer equivalence
check against a timely original. Pixel QA and placebo matching on
2025 stay blocked until that issue is resolved. Preserve the
registration thresholds and both target season denominators. No new
2025 or reserve yield access is authorized by this source addendum.

[NASA CMR provider dates](https://wiki.earthdata.nasa.gov/spaces/CMR/pages/135834714/Provider%2BDates)
· [LP DAAC access guide](https://github.com/nasa/LPDAAC-Data-Resources/blob/main/guides/NASA_LPDAAC_Data_Access_Guide.md)
