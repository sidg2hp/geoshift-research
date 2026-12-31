# Dated crop fusion development design

This prospective development comparison tests whether county vegetation
adds predictive value to retrospective weather under whole-state and
forward-time shift. It preserves the same base question as the earlier
CropNet pilot. Imagery obeys the registered observation-day and archive
checks. Revised weather limits the interpretation to a retrospective
evaluation. A separate custodian must approve any future confirmatory
outcome join.

## Outcome boundary and folds

- Use Minnesota, Missouri, South Dakota and Wisconsin for development.
  These states were the first technical audit. Keep Indiana, Kansas,
  Kentucky and Michigan in outcome reserve. This six-county-per-state
  roster is too small to designate as the final confirmatory sample.
  No package or user should give this development command reserve labels.
- Require a dated, count-audited USDA source for annual county corn
  grain yield in bushels per acre. Keep suppression and unavailable
  outcomes explicit. Verify county FIPS, year, survey source, total
  category, units and release time before the join. NASS reinstated
  the 2024 county corn program and listed May 6, 2025 for release.
  Published outcomes for a held-out year are the test target only.
- Require the existing full pixel and weather audit receipts and the
  pixel feasibility gate. For every development state-year require at
  least four usable outcomes and at least four eligible imagery rows with
  ground truth. For the primary test, hold one development state out
  entirely and test on 2024. Train on 2022–2023 in the other development
  states with yield releases strictly before July 25, 2024 UTC. Embargo
  source counties within 40 km of any target polygon. A secondary
  whole-state split uses all three years and estimates retrospective
  geographic transfer with no claim about chronology of training.
- Fit fixed Ridge with alpha 10 and source-only standardization.
  The anchor uses the 32 monthly weather features and the two native
  projected coordinates. Fit fusion on eligible source rows with
  weather, imagery summaries and acquisition quality. Fit a quality-only
  arm on the same rows using weather and acquisition quality. All image
  and quality arms fall back to the common anchor on ineligible rows.
- Preregister one within-state, within-year matched image randomization.
  Match the source and target partitions separately, with no self matches,
  at least 50 km between representative points and at most 15 percentage
  points between common valid fractions. Choose the globally minimum
  distance assignment, with an added 100 km cost per unit fraction
  difference. Shuffle the entire imagery vector and keep the recipient's
  weather and quality unchanged. Failure to find a perfect permutation
  makes that fold's placebo unresolved and closes the gate.

## Readout and claim boundary

Report per-state and equally state-weighted macro MAE for the same
label-observed all-county and imagery-eligible rows, including coverage.
Require lower primary macro MAE for genuine fusion versus the weather,
quality-only and shuffled controls, and a reduction over the weather
anchor in at least three of four primary state folds. The secondary
result provides a robustness check. A pass permits planning a larger
development study. This design is exploratory with small fixed-state
support. It cannot establish a routing advantage, operational
availability of revised weather or population-level generalization.

[USDA 2024 county release schedule](https://data.nass.usda.gov/Newsroom/Notices/2025/03-19-2025.php)
