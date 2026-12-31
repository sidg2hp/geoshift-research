# The 2025 donor advantage changes direction across learners

**The registered linear Ridge result did not carry over to the three nonlinear settings.** All three had lower error with aligned imagery on the same 58 observed matches. Only the RBF kernel Ridge aligned-minus-donor interval excluded zero among these three. This [exploratory analysis](ARCHITECTURE_2025_PLAN.md) reuses known outcomes. It cannot serve as an independent replication or change the [registered result](PIVOT_2025_ALTERNATIVE_WINDOW_RESULTS.md).

## Common comparison

We used the [2024 learner factories](../src/geoshift/modis_architecture.py) unchanged. The day-161/day-177 optical features, operational HRRR, history, eligibility rules, embargo, source order and assignments are those of the 2025 study. All matched arms used the same 165 released source outcomes. The history and weather anchor used 196. The denominator is 58 observed matches in ten states. Each state carries equal weight. Units are bushels per acre.

| Learner | Anchor | Recipient only | Donor | Aligned | States favoring donor |
|---|---:|---:|---:|---:|---:|
| Linear Ridge | 21.99 | 23.84 | 22.98 | 26.06 | 9/10 |
| RBF kernel Ridge | 22.65 | 22.46 | 22.35 | 21.50 | 2/10 |
| Extra Trees | 29.68 | 28.96 | 27.50 | 26.89 | 2/10 |
| Histogram boosting | 32.33 | 28.93 | 27.35 | 26.43 | 3/10 |

We compute differences before rounding. Positive penalties favor the control. The last column subtracts the linear Ridge donor penalty from the learner's donor penalty in each of the same 2,000 paired within-state draws (seed 731).

| Learner | Aligned − donor [95%] | Aligned − recipient [95%] | Change in donor penalty vs Ridge [95%] |
|---|---:|---:|---:|
| Linear Ridge | +3.08 [1.20, 4.93] | +2.22 [0.42, 4.03] | Reference |
| RBF kernel Ridge | −0.85 [−1.47, −0.22] | −0.97 [−1.85, −0.07] | −3.93 [−5.93, −1.87] |
| Extra Trees | −0.61 [−1.51, 0.28] | −2.07 [−2.88, −1.19] | −3.69 [−5.73, −1.63] |
| Histogram boosting | −0.92 [−2.01, 0.22] | −2.51 [−3.86, −1.18] | −4.00 [−5.72, −2.20] |

The intervals condition on the fits, cohort, state set and assignments. They do not adjust for multiple comparisons or spatial dependence. The bootstrap comparison with Ridge asks whether the contrast changes between models. This differs from testing whether any individual learner benefits from alignment. Extra Trees and boosting improved on removing imagery, but the estimated improvement shrank when compared with donors.

## How much can the target assignment matter?

For each fitted donor model, predict each feasible recipient–donor combination and assign an edge cost equal to the aligned absolute error minus the donor absolute error. Missing outcomes have zero cost on the observed denominator and retain their donor slots. Minimize and maximize the sum over permutations within each state, then average state means. For the full roster, the reverse triangle inequality bounds an unknown loss difference by the absolute forecast gap in either direction. Each endpoint is attained by setting each missing outcome to one of the two forecasts. Reoptimize with these costs and full state denominators.

| Fixed source fit | All target maps, 58 observed | All target maps and missing yields, 72 matched |
|---|---:|---:|
| Linear Ridge | [2.49, 3.65] | [1.20, 3.90] |
| RBF kernel Ridge | [−1.44, −0.38] | [−1.49, 0.36] |
| Extra Trees | [−0.81, −0.36] | [−0.95, 0.22] |
| Histogram boosting | [−1.34, −0.49] | [−2.02, 0.29] |

These deterministic extrema describe a fixed matched roster, fixed source fits and the original feasibility thresholds with no cost-optimality requirement. They answer a different question from resampling counties. The observed rankings survive every feasible target map. All three nonlinear full-roster ranges include zero. The exercise does not establish how a different training assignment, crop, geography or season would behave.

## Verification

The original Ridge forecasts and conditional intervals reproduced. A separate local check reran the original 2025 forecasting and scoring functions for all four learners and enumerated 8,165 state-level maps per learner. It reproduced the point estimates, both control intervals and all four bound endpoints for each learner within 1e−9. The 2026 forecasts were unchanged. No new target or reserve outcomes were acquired.

- [Aggregate state results](../evidence/architecture-2025.json) and [offline verification](../evidence/verify.py)
- [Analysis implementation](../src/geoshift/modis_architecture_2025.py) and [synthetic regression tests](../tests/test_architecture_2025.py)

With the original private receipts, run `PYTHONPATH=src .venv/bin/python -m geoshift.modis_architecture_2025`. Results are stored separately under the 2025 score directory. The public aggregates support arithmetic checks only.
