# Forecast-time imagery availability and predictive value under geographic shift

## Main claim

In a preregistered 2025 county corn yield study across ten held-out
states, switching to a later early-season Terra window more than
doubled the number of counties with usable imagery and cleared the
matched-placebo support gate. On the resulting 58 observed matched
counties, linear Ridge forecasts using aligned imagery had 3.08 bu/acre higher
equal-state MAE than forecasts using matched donor imagery
(95% paired conditional interval 1.20–4.93) and 2.22 higher MAE
than the recipient-only control (0.42–4.03). The original storage,
time-cutoff and QA checks established source availability. The
matched controls established that the aligned-image model failed
to add predictive value in this study.

The [same-season nonlinear comparison](ARCHITECTURE_2025_RESULTS.md)
reversed the point estimate for all three learners on these 58 recipients.
RBF kernel Ridge, Extra Trees and boosting favored alignment by 0.85,
0.61 and 0.92 bu/acre. Only the kernel Ridge interval excluded zero
among these three. The observed signs persisted across every feasible
target assignment with fixed fits. Allowing missing outcomes to vary
removed this guarantee for the nonlinear models. These are post hoc
results, and they leave the 2026 replication unchanged.

The contribution is an auditable evaluation that separates
forecast-time archive availability, pixel support, matchability
and the predictive value of image alignment. The 2025 result
shows why each stage matters. Better image availability enabled
the test, yet the linear Ridge image adjustment worsened predictions.
The post-outcome diagnostics reproduce both registered fits and
show that most of the loss appears when changing the fitted model.
[2025 registered comparison](PIVOT_2025_ALTERNATIVE_WINDOW_RESULTS.md)
· [Fit and image diagnostics](PIVOT_2025_ATTRIBUTION_DIAGNOSIS.md)
· [2024 learner sensitivity](ARCHITECTURE_2024_RESULTS.md)

## Claims and scope

- The coverage comparison uses the same 120 planned counties and
  the same QA rule. The earlier window failed support before
  scoring. Accuracy cannot be compared across the two windows.
- The main performance result is conditional on the 58 observed
  matches, these ten states, the 2025 season, the registered
  imagery features, and the specified Ridge fits. The all-observed
  policy also lost to the history-and-weather anchor.
- The earlier 2024 replay and different weather track are
  development and sensitivity evidence. The results do not
  establish weather revisions as the cause of the differences.
- Mao and the failed routing experiments are baselines and
  supporting evidence. The paper makes no claim of router
  superiority or transfer savings from a pre-acquisition policy.
- An A* submission still faces a scope objection. One independently
  scored year, one imagery product and a fixed set of regions
  establish a concrete failure case. A claim of generality needs
  replication in additional untouched years or regions. The
  original Indiana, Kansas, Kentucky and Michigan reserve stays
  sealed.
- The [Cornell source audit](PIVOT_INDEPENDENT_GEOGRAPHY_RESULTS.md) and [separate NASS screen](PIVOT_NASS_GEOGRAPHY_RESULTS.md) both stopped before new outcome access. Only two of 22 states and 20 potential recipients qualified in the latter, below six and 30. Neither provides a new accuracy estimate.
