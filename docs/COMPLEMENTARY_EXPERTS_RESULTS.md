# Complementary expert development results

This report records the original 32-pair screen and initial roster
lock. The later [historical-yield screen and fresh test](COMPLEMENTARY_EXPERTS_YIELD_HISTORY_RESULTS.md)
reports the qualifying pair and the scored comparison.

The two screens evaluated 32 weather and imagery pairs on the same
2024 forward held-state development folds. The folds include 88 observed
county yields, with 80 passing imagery QA. Each state's mean absolute
error (MAE) receives equal weight. All scores below are in bu/acre.

| Weather expert | Imagery expert | Weather MAE | Always fuse MAE | 50:50 blend MAE | Oracle MAE | Headroom |
|---|---|---:|---:|---:|---:|---:|
| Incumbent | Incumbent | 20.63 | 17.42 | 18.27 | 14.88 | 2.54 |
| Incumbent | Canopy | 20.63 | 15.81 | 17.23 | 13.84 | 1.97 |
| Weather blend | Canopy | 22.13 | 15.77 | 17.37 | 13.98 | 1.79 |
| Incumbent | Residual | 20.63 | 23.20 | 20.71 | 13.31 | 7.31 |
| Climate analog | Canopy | 20.74 | 16.02 | 17.38 | 14.06 | 1.96 |
| Extra Trees | Canopy | 20.55 | 16.02 | 17.36 | 14.09 | 1.93 |

Headroom is the best fixed policy's MAE minus the rowwise hindsight
oracle's MAE. The fixed policies are weather only, always fuse and the
50:50 blend, with weather fallback whenever imagery fails QA. The
canopy expert paired with incumbent weather improved always fuse by
1.61 and the oracle by 1.04, while headroom fell by 0.57. The residual
expert's larger headroom came with a best fixed score worse than the
incumbent's. Both screens returned zero qualifying pairs. The second
screen was an exploratory follow-up on the same development states.
No router was fit or tuned for this study.

## Fresh test status

The local preregistration freezes 58 counties in Mississippi (11),
New York (14), North Carolina (15) and Texas (18). Archived Terra
version timing and retrospective weather were verified for all 58.
The shared timing receipt retains a legacy 12-per-state gate, so its
aggregate flag is false for Mississippi's 11 even though every county
has timely files. The fresh protocol requires ten counties per state
at roster lock. Pixel QA and the observed-outcome support gates have
yet to be evaluated.

The protocol specifies always fusing and Mao's deferral baseline with
matched experts. Its development gate remains closed. The fresh cohort
outcomes and the original Indiana, Kansas, Kentucky and Michigan
reserve outcomes remain sealed. These scores measure development
accuracy and potential switching gain, with no fresh-state evidence
for a routing improvement.

- [First development screen](COMPLEMENTARY_EXPERTS_DEVELOPMENT.md)
- [Weather follow-up screen](COMPLEMENTARY_EXPERTS_WEATHER_FOLLOWUP.md)
- [Fresh-state preregistration](COMPLEMENTARY_EXPERTS_FRESH_PREREGISTRATION.md)
