# Fresh-geography test of a source-stability router

Test Arkansas, North Dakota, Pennsylvania and Tennessee. Their study-period
county outcomes have not been used in GeoShift. Keep Indiana, Kansas,
Kentucky and Michigan sealed. Source training and policy fitting use
2022–2023 outcomes from Iowa, Minnesota, Missouri, Ohio, South Dakota
and Wisconsin released before July 25, 2024. Test only 2024. Apply a
40 km polygon embargo from the complete fresh roster to source training.
Within sources, learn from whole-state out-of-fold expert predictions
with the same additional inner embargo.

Use the frozen pre-period production screen of at least one million
bushels in two of 2017–2019. In each fresh state take up to 18 counties
with the existing deterministic hash order and 45 km separation. Require
at least 12 per state. No replacement is allowed after registration.
Use the existing retrospective weather summary through July 24, Terra
days 145 and 177, verified archive versions before July 25, 1 km buffer,
rank-zero quality and 70% common support. Reserve 48 MiB of raster
ranges per state. Score all observed county yields, with a common
weather fallback on ineligible or unavailable imagery. Require seven
observed yields and six paired eligible rows per state or stop before
computing a comparison. Keep other archive outcomes outside the task.

## Source-stability rule

Use the same frozen CatBoost weather and fusion experts for every
policy. The new rule defaults to fusion for available imagery. For a
fresh input it chooses weather only when local evidence for fusion
harm is stable across source domains. The five policy variables are
signed expert disagreement, common good-pixel share, mean late NDVI,
mean NDVI change, and June–July precipitation. Standardize with
source medians and interquartile ranges, replacing a zero scale by one.
For each of the six source states, obtain the eight nearest paired
source observations in standardized Euclidean distance. Admit that
state only if its eighth neighbor is within distance 3.
Require four admitted states. Compute each admitted state's mean of
clipped fusion-minus-weather absolute loss, clipped at ±40 bushels
per acre before averaging. Choose weather only when every leave-one-
admitted-state-out average of those state means exceeds 2 bushels per
acre. This is a conservative source-stability rule, without a statistical
certificate for unknown target domains.

Compare always fuse, the exact previous Mao two-expert logistic
adaptation, and the new rule. Report weather and an oracle as context.
Fit all policies before retrieving the target yields and hash the
prediction file before scoring. Use an identical outcome denominator,
equal-state MAE, wins by state, route counts, and 2,000 conditional
state-stratified county bootstrap draws (seed 731). A positive
development gate requires improvement of at least 0.5 bu/acre over
both named baselines, a positive lower endpoint against both, and
strict wins against both in at least three states. Treat the four-state
result as fresh development evidence, with no population-level or
real-time forecasting claim and no independent confirmatory access.

[Direct Mao comparator](https://proceedings.mlr.press/v235/mao24d.html)
· [Related group robustness objective](https://openreview.net/forum?id=ryxGuJrFvS)

The initial roster attempt considered Virginia and stopped before any
test weather, imagery or outcomes were accessed. Only nine Virginia
counties met the historic production and separation rules. Preserve that
attempt. The revised roster uses Arkansas under the identical historic
screen and retains the other three states. The replacement decision used
pre-period production and county geometry alone.
