# Six-state dated crop development comparison

Use the frozen 108 counties in Iowa, Minnesota, Missouri, Ohio, South
Dakota and Wisconsin. Indiana, Kansas, Kentucky and Michigan remain
in outcome reserve. Preserve the earlier four-state support failure.
The outcome-blind eligibility screen used published 2017–2019 corn
production, so the target population is established corn counties.

## Gates and outcome custody

Complete the frozen 324-row source audit and require its pixel gate.
Use the same immutable USDA survey snapshot and exact grain-yield parser
as the earlier development study. From the pinned repository commit,
retrieve only the 108 registered county files. Verify each raw file
against its Git tree blob ID, record exact bytes and SHA-256, and retain
missing and suppressed outcomes explicitly. Calendar release dates
bound the release of estimates. Weather and yield archive vintages
may reflect subsequent revisions, making this a retrospective analysis.
Hash the protocol, analytic source, roster, and all frozen input receipts
before requesting any study-period outcomes. Keep all reserved counties
outside the request and fit paths.

Require at least 10 labeled and 10 imagery-eligible labeled cases in
every state-year before any fit. If that condition fails, report the
exact support table and stop. Do not lower the floor or replace counties.

## Comparisons

Use the earlier fixed weather, acquisition-quality, vegetation-fusion and
matched-shuffle arms. The primary held-state evaluation tests 2024.
Train on other states in 2022–2023 with USDA releases before July 25,
2024 UTC. Embargo every source county within 40 km of any test county.
Require at least four represented source states and 40 eligible source
rows after the embargo. Use independent source and target donor
assignments, the frozen 50 km minimum and 15 percentage point quality
caliper, and the earlier minimum-cost rule. An infeasible shuffle stays
explicitly unresolved and prevents a pass. The secondary held-state
analysis uses all three years while respecting the same spatial embargo.
All methods use the same observed-outcome rows. The image, quality and
shuffle arms fall back to the common weather baseline on ineligible rows.

Keep standardized Ridge with alpha 10 as primary. Run a prespecified
nonlinear sensitivity with CatBoost MAE, 300 iterations, depth 4,
learning rate .04, random seed 731, one CPU thread, and no score-driven
tuning. Use the same cohort, arms and exact shuffles in both learners.
Compare all-row and eligible-row macro MAE across the six states. Publish
the state-level paired differences and a descriptive county bootstrap
for the primary fixed fitted predictions, stratified by state, 2,000
draws and seed 731, with no claim of independent draws across held
states or population inference. Preserve private out-of-fold predictions
and donor IDs for replay.

Require lower Ridge primary all-row macro MAE versus weather, quality
and matched shuffle, improvement over weather in at least five of six
states, and a positive lower endpoint of the descriptive paired interval
versus weather. The nonlinear sensitivity must agree on the signs versus
weather and shuffle before escalating. This stage tests transfer of
imagery signal. It does not evaluate selective routing or authorize
confirmatory access or external submission.
