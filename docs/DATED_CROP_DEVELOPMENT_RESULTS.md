# Dated crop development readiness

The registered three-year source audit resolved 144 county-years, of
which 122 passed the fixed 70% imagery coverage floor. Seven states
met the image-only feasibility gate across five native tiles. All 144
county-years had complete retrospective weather. Source feasibility
does not guarantee that published county-yield outcomes overlap imagery.

Of 72 planned county-years from the four designated development states,
54 had an observed USDA corn-grain yield in the pinned edition. Fifty
had both an observed yield and eligible imagery. The other four states
remained in outcome reserve. The first CDN label attempt failed its
strict header identity check. The [GitHub object recovery](DATED_CROP_DEVELOPMENT_LABEL_RECOVERY.md)
verified each of the same 24 immutable development files directly.

| Development state | 2022 labeled / paired | 2023 labeled / paired | 2024 labeled / paired |
|---|---:|---:|---:|
| Minnesota | 5 / 4 | 4 / 4 | 4 / 4 |
| Missouri | 4 / 4 | 5 / 4 | 3 / 3 |
| South Dakota | 5 / 5 | 3 / 2 | 4 / 4 |
| Wisconsin | 6 / 6 | 6 / 5 | 5 / 5 |

South Dakota in 2023 and Missouri in 2024 failed the registered floor
of four labeled and four paired rows in every development state-year.
The program stopped before any real fit or score. The weather, quality
and matched-shuffle pipeline ran on synthetic outcomes only. The V1
cohort remains frozen and the result status is insufficient support.

A new panel should sample counties with documented corn production in
years preceding the study, while keeping the imagery QA, the cutoff,
the negative controls and the outcome reserve. Freeze a larger,
county-disjoint cohort before requesting its study-period outcomes.
This changes the population to counties with established pre-period
corn production and should be reported as such.

The [fresh roster](DATED_CROP_ESTABLISHED_PRODUCTION_ROSTER.md) is now
frozen at 72 counties, 18 per development state. It excludes 64 prior
counties. The qualifying pools held 54 Minnesota, 38 Missouri, 33 South
Dakota and 45 Wisconsin counties. The historical source has production
and yield columns. The eligibility screen uses only corn production
reported in 2017–2019. No 2022–2024 outcome values entered this draw.

The [fresh input preflight](DATED_CROP_ESTABLISHED_INPUT_PREFLIGHT.md)
verified historical archive timing and weather for all 216 new county-years.
The registered four-tile threshold failed because the new counties cover
only `h10v04`, `h10v05` and `h11v04`. Keep this result frozen. Additional
counties need to add geographic support, and four outcome-reserve states
remain out of development fitting.

The [geographic extension](DATED_CROP_GEOGRAPHIC_EXTENSION.md) kept all
72 counties and added 18 each from Iowa and Ohio, disjoint from the
earlier CropNet scores. All 324 county-years across the six development
states passed the July 25 timing gate and had complete retrospective
weather. Four tiles qualify, including `h11v05`. All 72 required COG
headers were reverified from pinned receipts. The [extended pixel audit](DATED_CROP_EXTENDED_PIXEL_PANEL.md)
was registered and run.

### Six-state acquisition readout

The extended audit resolved all 324 rows and passed 290 on the original
70% common-pixel threshold. It reserved 449,460,590 range bytes across
four tiles. Ohio 2023 passed 7 of 18 counties, below the registered
12-county requirement. All other state-years cleared it. In the 11
Ohio failures, the median separate good-pixel share was 99.81% early
and 40.88% late. This locates the loss of common support in the fixed
late acquisition window. The primary six-state model gate failed and
no study-period label bytes were requested for the 108-county roster.
The [earlier Terra source check](DATED_CROP_EARLIER_TERRA_SUPPORT.md)
keeps the original run and tests the immediately preceding late window
under the same grid, timing and QA rules.

The preceding Terra window recovered 3 of 11 Ohio failures using
17,894,660 reserved range bytes. Even retaining all seven initial
passes would give only 10 of 18. The [separate Aqua check](DATED_CROP_AQUA_SOURCE_CHECK.md)
uses the same earlier Aqua window on all 18 Ohio counties so each has
the same state-year calendar. It leaves the original results intact.

The Aqua-only late window passed 2 of 18 counties. Terra-first
[dual-sensor fallback](DATED_CROP_DUAL_SENSOR_COVERAGE.md) passed 9 of
18, recovering two more counties than the original Terra schedule
without lowering the 70% threshold. The 12-county source gate still
failed. Across the pair, the replay verified the single-sensor counts
before considering any new fill pixels. The composite used 28,261,458
bytes of range reservations for this state-year.

### Retrospective fallback evaluation

A separately preregistered [attrition comparison](DATED_CROP_ATTRITION_POLICY.md)
kept the entire original Terra roster and assigned the common weather
fallback to image-ineligible cases. The private snapshot supplied 284
of the 324 outcomes, including 252 paired rows. The primary whole-state
and forward-year test scored all 88 observed 2024 outcomes, with 80
image-eligible. The source embargo used every fixed target polygon,
including unlabeled counties.

| Held-state analysis | Learner | Weather MAE | Quality-only MAE | Fusion MAE |
| --- | --- | ---: | ---: | ---: |
| Forward 2024 | CatBoost | 20.63 | 21.51 | 17.42 |
| Forward 2024 | Ridge | 34.88 | 34.97 | 24.37 |
| All years | CatBoost | 23.75 | 24.08 | 21.56 |
| All years | Ridge | 21.56 | 22.21 | 19.77 |

The unit is bushels per acre, with equal state weighting. Both learners
improved over weather in five of six forward folds. CatBoost worsened
in Missouri by 4.55 and Ridge worsened in Ohio by 15.96. The respective
conditional paired improvement intervals were [1.29, 5.12] and
[8.10, 12.87]. These hold the models and states fixed and do not
establish population-level generalization. The complete matched shuffle
resolved only for Missouri in the forward study, so the prespecified
escalation gate failed.

In a [separate partial-permutation sensitivity](DATED_CROP_PARTIAL_PLACEBO.md),
both image arms fell back to weather for unmatched targets and used
the same matched source rows. Forward macro MAE for CatBoost was
17.88 with real imagery and 21.30 with the swap. For Ridge it was
24.57 with real imagery, 35.18 with the minimum-cost swap and 33.95 to
36.55 across eight prespecified cost-jitter alternatives. This is
supporting development evidence collected after seeing the original
comparison. It does not replace the original complete-permutation gate.

### Nested routing diagnostic

The [direct routing comparison](DATED_CROP_ROUTING_DIAGNOSTIC.md) used
the same CatBoost experts and six forward folds. It trained the routing
models on source-only, whole-state out-of-fold expert predictions.

| Policy | Macro MAE | Fusion routes / image eligible |
| --- | ---: | ---: |
| Weather | 20.63 | 0 / 80 |
| Always fuse when eligible | 17.42 | 80 / 80 |
| Low expert disagreement | 20.51 | 40 / 80 |
| Geographic and quality-only gain | 20.68 | 30 / 80 |
| Full gain Ridge | 18.46 | 75 / 80 |
| Mao two-expert deferral | 17.43 | 78 / 80 |
| Per-row oracle | 14.88 | 50 / 80 |

The full gain route was worse than unconditional fusion in Iowa and
Ohio, and tied in the other four states. Its gain over unconditional
fusion had a conditional paired interval of [−2.00, −0.27] bushels per
acre. The Mao comparator chose fusion on 78 of the 80 eligible cases
and had virtually the same macro MAE as always fusing. The oracle
shows loss differences that a policy could exploit with hindsight.
The observed policies do not demonstrate that ability on held-out states.
