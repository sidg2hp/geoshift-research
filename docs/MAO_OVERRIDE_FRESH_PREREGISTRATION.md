# Fresh-state preregistration for source-supported Mao overrides

## Cohort and custody

Freeze a third geographically disjoint 2024 crop development cohort
in Alabama, Colorado, Georgia, Louisiana, South Carolina and Virginia.
The states span the Southeast, Gulf Coast, Mid-Atlantic and western
production regions. The outcome-free feasibility check used 2017–2019
production and county geometry. Virginia's earlier feasibility check
ended at roster construction, before inputs or study outcomes were
opened. All study-period county yields in these six states remain
sealed at registration.

Use at least 500,000 bushels of published corn production in two of
2017–2019, with the existing deterministic hash order, 45 km separation
within each state and a cap of 18 counties per state. The lower historic
production floor preserves geographic breadth on the remaining states.
Freeze every selected county and require at least eight per state at
roster lock. Do not replace or drop states after registration. Compare
this trial's policies within the same roster. The different production
screen affects comparability of aggregate scores across trials.

Exclude all prior crop development and outcome-tested states. Keep
Indiana, Kansas, Kentucky and Michigan outside every request and fit.
The already scored 2024 trial in Mississippi, New York, North Carolina
and Texas informed this design. Use only the original six source states
and released 2022–2023 rows for any fit. Keep the 40 km polygon embargo
against the entire target roster, with an additional 40 km whole-state
embargo for the inner expert fits.

## Fixed experts and router

Use the selected history-plus-weather anchor and canopy CatBoost from
the last trial, with the identical historical snapshot, features,
fitting recipe and missing-history fallback. Train per the registered
source split and share each forecast across every arm. Use 2024 Terra
days 145 and 177, archived before July 25, the native grid, 1 km buffer,
rank-zero QA and 70% common support. Keep retrospective weather through
July 24 and the 48 MiB raster-range cap per state. Report every source
failure. All arms fall back to the anchor when imagery is unavailable.

For eligible imagery, preserve the previous loss-weighted logistic Mao
adaptation exactly. The candidate starts with that decision. For each
target, calculate source support in the old router's five features and
robust scaling, using the eighth-neighbor radius of three in each source
state. With fewer than four admitted states, follow Mao.

Fit a standardized Ridge (alpha 10) to the clipped fusion-minus-anchor
absolute loss difference on the inner held-state paired expert
predictions from source data. Clip at ±40 bu/acre. Use the old five
features (signed expert disagreement, common quality, late NDVI, NDVI
change and June–July precipitation), plus the anchor prediction and
absolute expert disagreement. Fit one replica per omitted source
state, omitting that state's loss records and weighting the included
states equally in both standardization and regression. Normalize the
fit weights to mean one. Score each replica on the fresh row. Override
Mao only when **every** replica predicts a gain exceeding 2 bu/acre
for the opposite expert. Positive fusion-minus-anchor loss favors the
anchor. This unanimity is a sensitivity check on the fitting sample.
It supplies no statistical coverage guarantee for new states.

Lock this single candidate, all hyperparameters and expected result
schema before testing. Run any implementation checks on the original
source geography. Their scores are exploratory and cannot change this
lock. The already scored North Carolina outcomes never enter fitting
or model selection over a collection of candidates.

## Comparison and decision

Export identical expert predictions, always-fuse, Mao, candidate,
anchor-only and fixed 50:50 blend forecasts before accessing the new
2024 labels. Freeze the complete key list, acquisition receipts,
released source rows, model and scoring code, solver versions and
predictions by hash. Require at least 24 imagery-eligible counties,
including at least four in each of at least four states, before
outcome retrieval. Under separate execution, retrieve only locked
county outcomes from the same archived immutable NASS survey edition.
After the join, require at least five observed yields in every state
and at least 24 observed imagery-eligible yields, including at least
four in each of at least four states. Report support failures and stop
if the thresholds fail. Include every observed county in its state's
score, including the fallback rows.

Report equal-state MAE, candidate gains against the two named
baselines, the 95% paired conditional intervals from 2,000
state-stratified county bootstrap draws (seed 731), per-state gains,
support and override counts, and post-lock oracle error. The primary
gate requires at least 0.5 bu/acre improvement over both Mao and always
fusing, lower endpoints above zero against both, and strict wins
against both in at least four of the six states. Also require lower
MAE than the fixed blend for a provisional main-track signal. Report
exact agreement with Mao if there are no overrides. The bootstrap
conditions on these six states. The study has no prespecified power
estimate for generalization to new states, and confers no access to
the original confirmatory reserve.

[Original historical expert protocol](COMPLEMENTARY_EXPERTS_YIELD_HISTORY.md)
· [Previous Mao adaptation](COMPLEMENTARY_EXPERTS_FRESH_PREREGISTRATION.md)
