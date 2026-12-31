# Retrospective weather comparison on the 2024 replay

The two weather tracks use the same frozen source training rows,
county roster, matched donor assignments, imagery receipts, outcomes
and Ridge settings. The comparison contains 98 observed target
counties, with 58 matched observed counties in nine states. No 2025
outcomes enter this analysis.

| Matched comparison arm | Operational HRRR MAE | Retrospective nClimGrid MAE |
|---|---:|---:|
| History and weather anchor | 26.38 | 25.44 |
| Recipient only with QA | 35.62 | 35.88 |
| Matched donor imagery | 37.25 | 33.38 |
| Aligned imagery | 37.76 | 31.98 |

All scores are equal-state MAE in bu/acre. Aligned imagery's gain
over the recipient-only control was −2.14 with operational weather
and +3.90 with retrospective weather. The retrospective conditional
95% interval was [0.25, 7.53]. Its gain over matched donor imagery
was −0.51 with operational weather and +1.40 with retrospective
weather. The retrospective conditional interval was [−2.24, 5.05].
The retrospective aligned arm still trailed the common history and
weather anchor. On all 98 observed outcomes, aligned imagery scored
31.68 using HRRR and 27.63 using nClimGrid. The respective anchors
scored 25.21 and 24.43.

The weather tracks differ in data source, temporal sampling and spatial
aggregation. These values describe the fixed 2024 development replay
under those two inputs. They cannot isolate the effect of weather
revision timing. The retrospective sensitivity supplies no change to
the registered primary operational result or the sealed 2025 test.

Replay with `PYTHONPATH=src .venv/bin/python -m geoshift.modis_pivot_retrospective`.
