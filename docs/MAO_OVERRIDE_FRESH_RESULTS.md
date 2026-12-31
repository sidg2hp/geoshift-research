# Source-supported Mao overrides on six fresh states

## Pixel QA and prediction lock

Pixel QA finished for all 62 registered counties. Forty passed the
70% common-support threshold with the registered native-grid and
rank-zero checks. The remaining 22 were below the support floor.
There were no transport or budget failures. The run reserved
105.33 MiB of raster ranges across the six states, within the
48 MiB per-state cap. All six states met the preregistered
four-county imagery floor.

| State | Frozen counties | Passed pixel QA | Below support floor | Overrides of Mao among eligible counties |
|---|---:|---:|---:|---:|
| Alabama | 8 | 4 | 4 | 0 |
| Colorado | 9 | 9 | 0 | 0 |
| Georgia | 12 | 4 | 8 | 0 |
| Louisiana | 11 | 9 | 2 | 3 |
| South Carolina | 9 | 6 | 3 | 0 |
| Virginia | 13 | 8 | 5 | 3 |
| Total | 62 | 40 | 22 | 6 |

The original history-plus-weather and canopy expert recipes were
used for all arms. Historical data were available for all 62 target
counties. The fit used 196 released source rows, with 172 eligible
source-held-state pairs for fitting both routers. Predictions were
locked for all 62 counties before outcome retrieval. Every arm used
the history-plus-weather anchor when imagery failed QA.

The locked candidate disagreed with Mao only in Louisiana and
Virginia. Consequently it could win strictly against Mao in at most
two states. The four-state joint-win criterion was already out of
reach from the model's actions alone. The protocol still calls for
the joint-support check and paired scoring when support is sufficient.

## Locked outcome comparison

The joint support gate passed with 52 observed 2024 county yields,
including 33 with usable imagery. Every state supplied at least five
outcomes. Five states supplied at least four paired outcomes.
All 52 observed yields enter their state's MAE.

| State | Observed | Paired | Always fuse | Mao | Override router | Oracle |
|---|---:|---:|---:|---:|---:|---:|
| Alabama | 8 | 4 | 42.11 | 42.11 | 42.11 | 38.51 |
| Colorado | 7 | 7 | 50.05 | 18.96 | 18.96 | 18.96 |
| Georgia | 7 | 2 | 34.03 | 22.90 | 22.90 | 22.90 |
| Louisiana | 10 | 8 | 29.62 | 25.15 | 25.95 | 24.46 |
| South Carolina | 7 | 4 | 38.52 | 18.88 | 18.88 | 18.04 |
| Virginia | 13 | 8 | 30.97 | 29.64 | 28.03 | 24.35 |
| Equal-state MAE | 52 | 33 | 37.55 | 26.27 | 26.14 | 24.54 |

Always-fuse error fell by 11.41 bu/acre under the override router,
with a 95% conditional interval of [6.74, 16.57]. Its gain over
Mao was 0.14 bu/acre, with an interval of [−0.34, 0.75]. The
anchor-only score was 26.37 and the fixed 50:50 blend scored
30.46 bu/acre. The intervals use the 2,000 registered paired
county bootstrap draws and condition on the six fixed states.

All six overrides had observed outcomes and chose imagery where
Mao chose the anchor. Their net effect was a 1.61 bu/acre gain over
Mao in Virginia and a 0.80 bu/acre loss in Louisiana. The two
routers tied in the other four states. Virginia was the only state
with a strict win against both baselines. The candidate failed the
0.5 bu/acre practical gain, positive lower interval endpoint and
four-state joint-win criteria against Mao. The locked test supplies
no fresh superiority result over Mao or main-track signal for the
router.

The scored county requests were confined to the 62 locked fresh
keys. The original Indiana, Kansas, Kentucky and Michigan reserve
outcomes remain sealed.

[Preregistered design](MAO_OVERRIDE_FRESH_PREREGISTRATION.md)
