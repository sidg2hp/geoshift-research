# Historical yield experts and fresh-state routing

The frozen development screen used 2017–2021 county corn yields as a
pre-season productivity signal. All 88 observed development counties
had at least three usable historical yields. The same six forward
held-state folds and 40 km polygon embargo were used for every pair.

| Image-independent expert | Image expert | Anchor MAE | Always fuse MAE | Fixed blend MAE | Oracle MAE | Headroom | Gate |
|---|---|---:|---:|---:|---:|---:|---|
| Incumbent weather | Incumbent fusion | 20.63 | 17.42 | 18.27 | 14.88 | 2.54 | Reference |
| History | Incumbent fusion | 15.68 | 18.36 | 15.37 | 11.40 | 3.97 | Fail |
| History | Canopy | 15.68 | 16.76 | 14.43 | 11.11 | 3.32 | Pass |
| History and weather | Incumbent fusion | 20.83 | 17.80 | 16.89 | 10.84 | 6.05 | Fail |
| History and weather | Canopy | 20.83 | 16.19 | 15.26 | 10.07 | 5.19 | Pass, selected |

All MAEs are equal-state macro averages in bu/acre. Headroom is the best
fixed policy's MAE minus the two-expert hindsight oracle MAE. The
selection rule prioritized always-fuse MAE among the two passing pairs.
The selected pair improved fusion by 1.22 and the oracle by 4.81
bu/acre, while adding 2.65 bu/acre of headroom. The simpler historical
anchor produced the best fixed blend in this development screen.

The fresh cohort had 58 frozen counties. Historical features were
available in 57, with the registered incumbent weather fallback for
one Texas county. Pixel QA admitted 39 counties (Mississippi 9, New
York 11, North Carolina 8 and Texas 11). The other 19 fell below the
common-support floor. The fresh lock used 196 source training records,
with 172 image-paired records carrying source-held-state predictions
for fitting the two routers. The predictions for all 58 counties were
frozen before any 2024 outcome retrieval.

## Locked fresh-state result

The outcome and imagery support gates passed with 46 observed yields
and 31 observed yields with usable imagery. Scores include every
observed county with the selected image-independent expert as fallback.

| State | Observed | Paired | Always fuse MAE | Mao MAE | Source-stability MAE | Oracle MAE |
|---|---:|---:|---:|---:|---:|---:|
| Mississippi | 8 | 6 | 26.60 | 19.90 | 20.79 | 19.37 |
| North Carolina | 12 | 7 | 42.78 | 26.35 | 40.71 | 26.35 |
| New York | 11 | 9 | 13.45 | 14.21 | 12.55 | 12.29 |
| Texas | 15 | 9 | 42.43 | 37.44 | 39.19 | 28.55 |
| Equal-state MAE | 46 | 31 | 31.32 | 24.47 | 28.31 | 21.64 |

The router improved on always fusing by 3.01 bu/acre, with a 95%
conditional bootstrap interval of [0.26, 6.21]. Its gain over Mao was
−3.84 bu/acre, with a conditional interval of [−7.75, 0.39]. New York
was the only state with a joint win, below the required three. The
router also trailed the 50:50 blend at 26.29 and the history plus
weather expert alone at 24.88. The frozen routing hypothesis failed.

The fresh oracle retains 3.25 bu/acre of headroom over the best fixed
expert policy and 2.84 over Mao. In North Carolina, source stability
used imagery on six of seven paired counties, whereas Mao used it on
one. Mao matched the hindsight oracle there. This is a descriptive
account of the observed loss, with no post-outcome router tuning.
This four-state study is evidence of complementary experts, with the
available switching gains largely uncaptured by the proposed router.
It does not meet the preregistered main-track signal. The original
Indiana, Kansas, Kentucky and Michigan reserves remain sealed.

- [History expert addendum](COMPLEMENTARY_EXPERTS_YIELD_HISTORY.md)
- [Fresh-state protocol](COMPLEMENTARY_EXPERTS_FRESH_PREREGISTRATION.md)
