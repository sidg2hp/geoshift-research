# Multi-year imagery-value replication start

The private preregistration freezes 108 training counties for
2022–2023 and 120 target counties for 2024–2025. The target
rosters cover ten states outside the six source states. The 2024
season is a replay of previously exposed outcomes. The 2025 season
was held for independent temporal replication under the original
registration.
Indiana, Kansas, Kentucky and Michigan remain outside all
county-level extraction, matching and label access.

## Source evidence and original access gate

For 2025, the 21 Planetary Computer COG layers from Terra day 145
were archived June 13, before the July 25 cutoff. The 21 registered
layers from day 177 were timestamped December 17, 2025, or January
24, 2026. Every county requires both periods. All 120 fail the
2025 mirror timing gate, and the audit requested zero late
raster ranges.

NASA CMR confirmed that all seven original day-177 MOD13Q1
granules matching the selected producer identities were inserted on
July 14. The verified early mirror timestamps and original late
granule metadata together establish publication evidence for both
phases in all 120 planned counties. The timely original late
granules have not been decoded or checked against the later COGs.
The direct protected NASA HDF probe returned HTTP 403 without
Earthdata authorization. The source receipt preserves both the
failed mirror gate and the separate original publication evidence.
There are zero qualified 2025 imagery rows under this route.
[NASA CMR provider dates](https://wiki.earthdata.nasa.gov/spaces/CMR/pages/135834714/Provider%2BDates)
· [LP DAAC access guide](https://github.com/nasa/LPDAAC-Data-Resources/blob/main/guides/NASA_LPDAAC_Data_Access_Guide.md)

The original weather inventory failed on one HRRR range index
updated April 18 for an April 15, 2024 operational GRIB. The
separate source recovery addendum verifies that each actual GRIB
analysis was archived within 12 hours. It accepts an index already
present by the forecast cutoff, then verifies the GRIB bytes and
analysis identity. Recovery verified all 64 scheduled cycles and
extracted complete operational weather features for all 456
planned county-years. It retrieved 159,489,301 bytes of bounded
GRIB message ranges (152.10 MiB). The nClimGrid retrospective
sensitivity also has complete weather vectors for all 456
county-years. Its [2024 comparison](PIVOT_RETROSPECTIVE_WEATHER_COMPARISON.md)
uses the same 98 observed outcomes and 58 matched counties.

## Matched placebo and development replay

The label-free donor lock found 101 matched source county-years in
2022, 86 in 2023 and 72 matched target counties in 2024. All 108
source counties cleared the 40 km target embargo. The model fit used
196 released source yields, 168 of them on matched rows. The 2024
archive supplied 98 observed target yields and 58 observed matched
rows in nine states. The matched comparison met the support floor
and uses the same recipients in all arms.

| Operational 2024 replay arm | Matched MAE (bu/acre) | All-observed MAE (bu/acre) |
|---|---:|---:|
| History and weather anchor | 26.38 | 25.21 |
| Recipient only with QA | 35.62 | 30.14 |
| Matched donor imagery | 37.25 | 31.27 |
| Aligned imagery | 37.76 | 31.68 |

Aligned imagery's gain over the recipient-only control was
−2.14 bu/acre on the matched comparison, with a paired conditional
95% interval of [−5.08, 0.74]. Its gain over the matched-image
placebo was −0.51, with an interval of [−2.47, 1.14]. These fixed
state results reuse previously exposed 2024 outcomes. Neither
2024 point estimate meets the preregistered positive-sign condition
for a provisional replication signal.

The original mirror route had zero imagery matches. A later
authorized recovery verified the seven original late-season
granules, completed QA on all 120 targets and found 22 matched
counties. That misses the registered floor of 30 and the required
number of matched states. The 2025 label gate remained closed.
[Completed native recovery and gate result](PIVOT_EARTHDATA_RECOVERY.md)

- [Pivot preregistration](PIVOT_IMAGERY_VALUE_PREREGISTRATION.md)
- [Outcome-blind source recovery addendum](PIVOT_SOURCE_RECOVERY_ADDENDUM.md)
