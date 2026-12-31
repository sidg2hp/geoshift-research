# GeoShift

**Does a forecast benefit from satellite imagery of the specific county being predicted?** GeoShift tests this question under geographic shift, with archived inputs and a matched image from another county as a control.

[2025 results](docs/PIVOT_2025_ALTERNATIVE_WINDOW_RESULTS.md) · [2025 nonlinear check](docs/ARCHITECTURE_2025_RESULTS.md) · [2024 model comparison](docs/ARCHITECTURE_2024_RESULTS.md) · [2026 replication](docs/PIVOT_TEMPORAL_2026_RESULTS.md) · [Verify the numbers](#verify-the-numbers)

**Research status · 31 December 2026.** The registered 2025 linear Ridge model favored donor imagery. On the same 58 observed matches, all three nonlinear models favored local imagery in an exploratory analysis. Only the RBF kernel Ridge interval excluded zero among those three. The 2026 replication has locked forecasts for 120 counties and no accuracy result yet. The original four-state outcome reserve remains sealed.

## What the experiment measures

A satellite image may reveal regional growing conditions even when its precise location contributes little. Removing imagery tests whether the model uses optical information. Replacing it with a comparable county's image tests whether the model benefits from alignment with the recipient.

We forecast county corn grain yield in bushels per harvested acre at a July 25, 00 UTC reconstruction origin. Each model predicts a deviation from historical county yield. We fit on 2022–2023 observations from 108 source counties in Iowa, Minnesota, Missouri, Ohio, South Dakota and Wisconsin. A 40 km embargo separates training and target geographies. The target roster contains 120 counties in Alabama, Colorado, Georgia, Louisiana, Mississippi, New York, North Carolina, South Carolina, Texas and Virginia.

| Forecast | What changes |
|---|---|
| History and weather anchor | Predicts deviations from historical yield using weather on the larger available training cohort |
| Recipient only | Uses recipient history, weather and image quality on the matched training cohort |
| Matched donor | Adds 15 optical features from a different county in the same state and year |
| Aligned | Adds the recipient's own 15 optical features |
| Always fuse | Trains on all eligible source observations and uses the anchor where imagery is unavailable |
| Mao-style router | Uses source cross-fitting to choose between the anchor and fusion |

The recipient, donor and aligned arms use the same matched training recipients. We change the image assignment in **both training and evaluation** and keep each recipient's weather, history and QA fixed. A separate diagnostic changes only the image at prediction time. The anchor and routing policies answer a broader deployment question because their training samples differ.

## Registered linear Ridge result · 2025

The first study paired Terra days 145 and 177. Only 33 counties passed pixel QA and 22 could be matched. The study stopped before scoring. A [separately registered follow-up](docs/PIVOT_2025_ALTERNATIVE_WINDOW_PREREGISTRATION.md) replaced day 145 with day 161 while keeping the roster, second date and thresholds fixed. This allowed an accuracy test. The failed window supplies no accuracy comparison.

| Stage | Original window | Follow-up |
|---|---:|---:|
| Target counties | 120 | 120 |
| Eligible imagery | 33 | 80 |
| Matched recipients before outcomes | 22 | 72 |
| States with at least three matches | 4 | 10 |
| Observed matched yields | Unopened | 58 |
| All observed yields | Unopened | 98 |

### Forecast errors

Mean absolute error (MAE) in bu/acre, averaged equally over states. Lower is better. The matched column isolates the common scored sample. The all-observed column includes fallback predictions for unmatched recipients in the three matched arms.

| Model | Matched, operational HRRR | All observed, operational HRRR | Matched, retrospective nClimGrid |
|---|---:|---:|---:|
| History and weather | **21.99** | **20.95** | 32.37 |
| Recipient only | 23.84 | 22.32 | 33.11 |
| Matched donor | 22.98 | 22.14 | **29.94** |
| Aligned | 26.06 | 24.28 | 37.66 |
| Always fuse | 26.71 | 24.91 | 37.92 |
| Mao-style router | 28.27 | 25.28 | 32.40 |

On the 58 observed matches, aligned imagery increased operational error by **3.08 bu/acre** against the donor (conditional 95% interval 1.20 to 4.93) and **2.22** against recipient only (0.42 to 4.03). It lost to the donor in nine of ten states. The registered criterion for an aligned advantage failed. The retrospective track changes sampling and aggregation as well as timing.

### What explains the gap?

- **Training matters.** Replacing the input image in the fitted aligned model reduced MAE by only 0.13. Averaging both substitution orders attributed 2.51 of the 3.08 difference to refitting and 0.57 to changing target images. This [post hoc decomposition](docs/PIVOT_2025_ATTRIBUTION_DIAGNOSIS.md) describes the fitted pipeline and cannot identify a biological cause.
- **Missing outcomes cannot reverse the ranking on the matched roster.** For any yield, the absolute difference between two absolute errors is bounded by the distance between forecasts. Using each state's full matched denominator, add and subtract its missing forecast gaps from the observed loss sum before averaging states. Across all completions of the 14 missing yields, the aligned penalty lies in 1.61–3.61 against the donor and 0.18–3.24 against recipient only, rounded. These are post hoc deterministic bounds. They exclude the 48 unmatched counties.
- **Uncertainty depends on the unit of analysis.** The registered intervals use 2,000 paired within-state county draws, seed 731. They condition on fixed states, models and assignments. Donor cycles and spatial correlation can make those intervals too narrow. Resampling whole states gives exploratory ranges of 1.21–4.98 against the donor and −1.86–7.27 against recipient only. Ten selected states cannot support national inference.

## Does the 2025 donor advantage hold across learners?

**No.** Keeping the 2025 data, training order, operational weather, matching and QA fixed, we applied the same nonlinear settings used in the 2024 development replay. The point estimates all changed sign relative to linear Ridge. This is a post hoc comparison on previously scored outcomes.

| Learner | Aligned MAE | Donor MAE | Aligned − donor [conditional 95%] | States favoring donor |
|---|---:|---:|---:|---:|
| Linear Ridge | 26.06 | 22.98 | +3.08 [1.20, 4.93] | 9/10 |
| RBF kernel Ridge | 21.50 | 22.35 | −0.85 [−1.47, −0.22] | 2/10 |
| Extra Trees | 26.89 | 27.50 | −0.61 [−1.51, 0.28] | 2/10 |
| Histogram boosting | 26.43 | 27.35 | −0.92 [−2.01, 0.22] | 3/10 |

Each observed ranking held across every feasible target reassignment with the source fits fixed. When all 14 missing outcomes could also vary, every nonlinear range included zero. Those bounds concern the full matched roster. The intervals above concern paired county resampling on observed matches. We did not change the locked 2026 models.

[2025 sensitivity plan](docs/ARCHITECTURE_2025_PLAN.md) · [Paired changes, assignment bounds and limitations](docs/ARCHITECTURE_2025_RESULTS.md) · [Aggregate results](evidence/architecture-2025.json)

### Earlier 2024 replay

We replayed the already-opened 2024 development cohort using the earlier day-145/day-177 window and operational weather. The original Ridge forecasts reproduced exactly. Each comparison below uses 168 released matched training examples and 58 observed matched recipients across nine states. Positive differences mean higher error with aligned imagery.

| Learner | Aligned MAE | Aligned minus donor [conditional 95%] | Aligned minus recipient |
|---|---:|---:|---:|
| Ridge | 37.76 | +0.51 [−1.14, 2.47] | +2.14 |
| RBF kernel Ridge | 23.64 | −0.12 [−0.70, 0.47] | −1.21 |
| Extra Trees | 25.67 | −0.52 [−1.20, 0.20] | −0.23 |
| Histogram boosting | 26.26 | −0.42 [−1.62, 0.79] | −2.49 |

Boosting improved over removing optical features by 2.49 but over donor imagery by only 0.42. Every donor interval includes zero. This exploratory check establishes neither equivalence nor a general disadvantage for aligned imagery. The season and window also differ from 2025. We did not use this replay to change the 2026 model.

[Development plan](docs/ARCHITECTURE_2024_PLAN.md) · [Full results and state wins](docs/ARCHITECTURE_2024_RESULTS.md) · [Implementation](src/geoshift/modis_architecture.py)

## Data and evaluation rules

1. **Check timing.** Verify archive identity and timestamps against the forecast origin. Operational weather uses 16 [NOAA HRRR](https://registry.opendata.aws/noaa-hrrr-pds/) cycles across April–July. The separate [archive recovery rule](docs/PIVOT_SOURCE_RECOVERY_ADDENDUM.md) specifies timestamp and index checks. These are retrospective reconstructions. Historical yield labels come from a later edition with earlier release dates.
2. **Check pixels.** Use Terra MOD13Q1 Collection 6.1 on its native grid. Erode county interiors by 1 km. Require valid NDVI, rank-zero reliability and dates within each composite on at least 70% common cells. Summarize early NDVI, late NDVI and their change by mean, standard deviation and three quantiles each.
3. **Assign donors before outcomes.** Maximize the number of feasible assignments, then minimize cost within state and year. Require 50–250 km separation, at most 0.15 difference in common coverage and at most 35 bu/acre difference in historical medians. Donors form cycles. Counts refer to recipients.
4. **Check support.** Require at least 40 released matched source rows across four states and at least 30 target matches with three or more in six states. Lock forecasts before acquiring evaluation yields. Repeat the target thresholds on observed matches and require at least five observed yields in each target state.
5. **Score once.** Use [NASS county estimates](https://www.nass.usda.gov/Surveys/Guide_to_NASS_Surveys/County_Agricultural_Production/) for annual survey corn grain yield, all practices. Keep suppressed and absent values missing. Report both matched and all-observed equal-state errors.

## Replication ledger

| Study | Evidence and decision |
|---|---|
| [2024 replay](docs/PIVOT_RETROSPECTIVE_WEATHER_COMPARISON.md) | Development outcomes had already been inspected. Keep separate from 2025. |
| [2025 first window](docs/PIVOT_EARTHDATA_RECOVERY.md) | Insufficient matched support after original-file recovery. Stopped. |
| [2025 revised window](docs/PIVOT_2025_ALTERNATIVE_WINDOW_RESULTS.md) | Scored on ten states. Aligned Ridge lost to both controls. |
| [Independent geography](docs/PIVOT_INDEPENDENT_GEOGRAPHY_RESULTS.md) | Could not verify the required raw yield history. Stopped before target outcomes. |
| [Separate NASS history screen](docs/PIVOT_NASS_GEOGRAPHY_RESULTS.md) | Two of 22 candidate states and 20 potential matches qualified. Required six and 30. Stopped. |
| [2026 temporal replication](docs/PIVOT_TEMPORAL_2026_RESULTS.md) | All 16 weather cycles verified. Rejected 42 late mirror layers. Verified 14 original NASA files. Of 120 counties, 65 passed QA and 58 matched. Eight states contributed at least three. Predictions locked, outcomes unopened. |

The **58 matches in 2026 are pre-outcome assignments**. The 58 in the scored 2025 sample have observed yields. The counts have different meanings.

The [2026 plan](docs/PIVOT_TEMPORAL_2026_PREREGISTRATION.md) tests whether both aligned penalties are at least 0.50 with positive lower endpoints. The opposite direction requires both at most −0.50 with negative upper endpoints. Other scored results are inconclusive. The [scoring procedure](docs/PIVOT_TEMPORAL_2026_SCORING.md) requires actual publication evidence and a reviewed snapshot. A scheduled date cannot open scoring. No polling or automatic evaluation is enabled.

## Verify the numbers

With Python 3.11–3.13, run the aggregate checks from the repository root. No packages, credentials, private files or downloads are needed.

~~~bash
python3 evidence/verify.py
~~~

[Operational aggregates](evidence/operational-2025.json) contain state errors, coverage counts and sums of missing forecast gaps. The six count fields are roster, original matches, revised QA passes, revised matches, observed outcomes and observed matches. The three missing fields are missing count, summed absolute aligned–donor forecast gap and summed absolute aligned–recipient forecast gap. The script recomputes macro errors and bounds and checks [2024 contrast arithmetic](evidence/architecture-2024.json) and [2025 learner contrasts](evidence/architecture-2025.json). It cannot refit models or reconstruct paired intervals from aggregates.

### Run the tests

With Python 3.12 and uv installed, use a fresh checkout.

~~~bash
uv sync --frozen --all-extras
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests
~~~

The release-to-score integration test uses synthetic outcomes and a mocked mirror. Its simulated decision supplies no evidence for 2026. The private replay and acquisition commands require the original receipts, data access and, for native MODIS, HDF4 support. They are outside the quick start.

## How the project evolved

The [original protocol](docs/RESEARCH_PROTOCOL.md) studied when a model should use imagery for housing. An [offshore calibration](docs/COMPOSITE_QA_PROTOCOL.md) checked reflectance scaling, nodata and grid alignment, including exact physical zero. Across [48 paired development sales](docs/COMPOSITE_COVERAGE_DIAGNOSTICS.md), a single scene passed on five and the composite on three. All 21 initially censored comparisons were resolved separately.

Crop experiments then tested whether a router could choose between weather and imagery under geographic shift. A [six-state override](docs/MAO_OVERRIDE_FRESH_RESULTS.md) improved on Mao by 0.14 bu/acre with a conditional interval of −0.34 to 0.75. It missed the registered superiority threshold. That motivated the [imagery-value study](docs/PIVOT_IMAGERY_VALUE_PREREGISTRATION.md). Earlier protocols and stopped studies remain in the repository to show how the question changed.

## Repository boundaries

- [Source](src/geoshift/) contains research pipelines. [Tests](tests/) cover fixtures, QA and scoring behavior. [Protocols and reports](docs/) record study-specific decisions. Registrations are local research records. Git publication dates do not independently authenticate when decisions were frozen.
- Raw imagery, parcel details, county-level labels and forecasts, private receipts, fitted weights and credentials stay outside Git. The original Indiana, Kansas, Kentucky and Michigan reserve remains excluded.
- The registered 2025 result concerns linear Ridge in one season. The exploratory learner comparison reuses those same outcomes. The geographic stops provide no accuracy evidence. A completed temporal comparison remains outstanding.
