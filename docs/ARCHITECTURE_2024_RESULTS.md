# Does the alignment result depend on the learner?

The [development plan](ARCHITECTURE_2024_PLAN.md) was saved locally before fitting alternatives. The 2024 outcomes and Ridge results were already known. This replay uses Terra days 145 and 177 and operational HRRR. It holds the donor map, matched rows, outcome receipts and feature definitions fixed. The original Ridge forecast lock and score reproduced exactly. Each learner fits 168 released matched source rows, with 58 observed matched targets across nine states. The anchor fits the larger source sample.

| Learner | Anchor | Recipient | Donor | Aligned | Aligned − donor [95%] | Losses / 9 | Aligned − recipient [95%] | Losses / 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ridge | 26.38 | 35.62 | 37.25 | 37.76 | +0.51 [−1.14, 2.47] | 6 | +2.14 [−0.74, 5.08] | 5 |
| RBF kernel Ridge | 23.68 | 24.85 | 23.77 | 23.64 | −0.12 [−0.70, 0.47] | 4 | −1.21 [−2.20, −0.32] | 5 |
| Extra Trees | 24.84 | 25.89 | 26.19 | 25.67 | −0.52 [−1.20, 0.20] | 3 | −0.23 [−1.11, 0.68] | 5 |
| Histogram boosting | 26.47 | 28.76 | 26.68 | 26.26 | −0.42 [−1.62, 0.79] | 4 | −2.49 [−3.78, −1.09] | 2 |

Equal-state MAE is in bushels per acre. Contrasts use unrounded scores. Losses count states where alignment increased MAE. Percentile intervals use paired within-state county draws conditional on the fits and assignments. They are descriptive and unadjusted for multiple comparisons.

The two controls answer different questions. Boosting improved on dropping optical features by 2.49, yet improved on donor imagery by only 0.42. None of the four donor intervals excludes zero. This does not establish equivalence. The evidence does not support a general claim that local imagery harms forecasting. The 2025 Ridge result concerns another season and early window. This replay cannot separate those changes or select a model for 2026.

The [aggregate file](../evidence/architecture-2024.json) contains unrounded results. With the original private development receipts, run PYTHONPATH=src .venv/bin/python -m geoshift.modis_architecture. New outputs are isolated below replay-2024/architectures-v1.
