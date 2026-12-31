# Development screen for complementary crop experts

Use the six existing development states and the frozen Terra imagery
and retrospective weather receipts. Use the same whole-state 2024 folds,
train on 2022–2023 with the existing release cutoff, and keep the 40 km
embargo against all frozen target polygons. These development outcomes
have already been used. They cannot establish performance on a new state.

The image-independent library contains the incumbent weather CatBoost,
a geography-free weather ensemble, and their equal blend. The
geography-free ensemble averages the incumbent CatBoost specification
without coordinates and a standardized Ridge with alpha 10 using four
monthly growing-degree-day, precipitation, dry-day and heat summaries.
These components offer nonlinear and regularized seasonal weather
responses without a direct spatial coordinate signal.

The image library contains the incumbent fusion CatBoost, a geography-
free canopy CatBoost, a cross-fitted canopy residual expert, and the
equal blend of the first two. The canopy CatBoost sees all archived
weather columns except coordinates, native imagery summaries and
acquisition quality. The residual expert starts with the geography-free
weather ensemble. Its target is the residual of that weather prediction
from an inner whole-state holdout with a separate 40 km embargo.
A standardized Ridge of alpha 10 learns from the 15 imagery summaries
and the June and July precipitation and hot-day counts. It adds 75%
of its predicted residual, capped at ±35 bu/acre before shrinkage.
Use the same fixed CatBoost settings for every relevant arm.
The paired weather expert is the common fallback for all image variants.

Score the full declared three-by-four Cartesian product. For every pair
report equal-state MAE for weather, always fusing, a 50:50 prediction
blend, and an oracle choosing the lower realized absolute error from
the two experts on each row. Measure oracle headroom against the best
of the three fixed policies. A pair qualifies if its always-fuse MAE
improves on incumbent fusion by at least 0.25 bu/acre, its weather MAE
is no worse than the incumbent by more than 0.25, its oracle MAE is at
least 0.25 lower than the incumbent oracle, and its headroom exceeds
the incumbent headroom by at least 0.25. Rank qualified pairs by lower
always-fuse MAE, then lower oracle MAE, then stable policy names.
If none qualifies, identify the development benchmarks and keep the
fresh trial and router fitting gated rather than claiming a stronger pair.
No router is fitted or selected in this screen.

The imagery residual is a comparator architecture, with no claim of
novelty from residual correction alone. [SAFE residual framework](https://arxiv.org/abs/2612.14638)
