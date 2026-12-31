# Exploratory weather fallback under imagery attrition

The frozen Terra trial failed its uniform source-support gate before
opening any yield values for the 108 counties. Two fixed-window source
checks also failed in Ohio 2023. Keep their results. This separately
registered retrospective study asks whether a deployed weather fallback
helps on the entire outcome-observed roster even when imagery availability
varies greatly across state-years. Its support rules respond to acquisition
coverage observed without study outcomes. Treat its findings as exploratory
and preserve every earlier gate failure.

Use the exact original 324 Terra pixel records and 324 weather records.
Use all 108 registered counties, with locations and timing exactly as in
the prior protocol. Obtain the same study-period outcomes from the frozen
USDA survey Git objects. Keep Indiana, Kansas, Kentucky and Michigan in
reserve. Retain all observed outcomes for scoring, including below-floor
imagery cases. Keep the rank-zero and 70% per-county eligibility rules.
Missing or suppressed outcomes appear explicitly in the receipt. No
county replacement, label imputation or outcome-dependent acquisition.

Hold one complete state out. The primary test is 2024, with training on
eligible source releases from 2022–2023. The secondary test holds the
state out across all three years. In both regimes embargo source counties
within 40 km of any frozen target county polygon, including counties with
unavailable outcomes. Require 10 observed and 10 image-eligible observations
in every held-out 2024 state, and at least 40 complete image-eligible source
rows across at least four geographically eligible source states in each
fold. Keep all available source outcome rows for the weather learner.
The weather fallback applies identically to each image-dependent policy.

Use the previously frozen Ridge and CatBoost settings, parallel weather,
quality-only, real-image and matched-shuffle policies, and state-macro
MAE. Use the previous within-state, within-year donor rule and recipient
quality controls. An infeasible matched shuffle is reported explicitly
and invalidates escalation; it does not erase other measured comparison
arms. Record every held-state coverage and paired gains, and report the
same conditional state-stratified bootstrap. Use the original five-of-six
and comparator gates as evidence for potential future work. This
experiment neither modifies the earlier source floor nor evaluates
a learned image-selection rule. Its inputs include retrospectively revised
weather and survey vintages, so claims about real-time forecasts and
confirmatory data stay out of scope.
