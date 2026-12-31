# Day-161 Terra follow-up results

This separate registration replaced Terra day 145 with day 161 and
kept day 177, the county roster, QA and matching thresholds fixed.
The 21 2025 early-layer COGs all had June 28 archive receipts,
before the July 25 cutoff. The seven already verified original
day-177 files were reused. The day-161 and day-177 source archives
likewise passed timing in 2022 and 2023.

The 2025 imagery audit admitted 80 of 120 counties, up from 33 in
the preserved day-145 run. The matched-placebo assignments contained
72 counties, up from 22. All ten target states supplied at least
three matches. The day-161 2022–2023 source audit produced 181
matched county-years and 165 usable released training yields on
those matches. Both pre-outcome gates passed.

The forecast lock contains both weather tracks for every target,
with Ridge fitted only on source states. The label inventory was
derived from the same immutable survey archive used in the earlier
trials. Only the 120 frozen target keys were admitted. The join
found 98 observed yields and 58 observed matched yields. Every
state had at least five observed yields and four observed matches.
The paired 2025 analysis therefore ran.

## Matched county results

| Arm | Operational HRRR MAE | Retrospective nClimGrid MAE |
|---|---:|---:|
| History and weather anchor | 21.99 | 32.37 |
| Recipient only with QA | 23.84 | 33.11 |
| Matched donor imagery | 22.98 | 29.94 |
| Aligned imagery | 26.06 | 37.66 |
| Always fuse | 26.71 | 37.92 |
| Mao | 28.27 | 32.40 |

These are equal-state MAEs in bu/acre, using the same matched
outcome denominator. Under verified operational weather, the
aligned arm was worse than recipient only by 2.22 bu/acre with a
conditional 95% interval of [0.42, 4.03], and worse than the matched
donor placebo by 3.08 with an interval of [1.20, 4.93]. The aligned
arm lost to the placebo in nine of ten states. Under retrospective
weather, aligned imagery also lost to both controls. This weather
product comparison mixes differences in timing, sampling and
aggregation.

On the all-observed denominator, operational anchor MAE was 20.95
and the aligned-with-fallback policy scored 24.28. Always fuse
scored 24.91 and Mao scored 25.28. The registered imagery attribution
test failed. The larger usable cohort made the comparison possible
and provided no evidence of added value from aligned imagery under
this design. This is an independent outcome read for the revised
2025 window, with the previously observed 2024 replay and the failed
day-145 gate preserved as separate results.

Replaying the prediction and scoring stages reproduced the locked
artifacts. The original Indiana, Kansas, Kentucky and Michigan
reserve remained sealed.

- [Window preregistration](PIVOT_2025_ALTERNATIVE_WINDOW_PREREGISTRATION.md)
- [Preserved day-145 gate failure](PIVOT_EARTHDATA_RECOVERY.md)
- [Post-outcome attribution diagnosis](PIVOT_2025_ATTRIBUTION_DIAGNOSIS.md)
