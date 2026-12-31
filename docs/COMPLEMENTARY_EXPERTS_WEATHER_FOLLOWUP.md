# Development follow-up for the weather expert

The initial 12-pair screen had no qualifying pair. The canopy expert
substantially improved always-fuse error, but its best strong weather
partner did not improve actionable oracle headroom. The residual
expert had considerably lower oracle error with a large loss from
always fusing. Preserve both findings.

Keep the source, folds, imagery forecasts, outcome denominator, expert
gates and ranking unchanged. Preregister a finite second screen of
four weather-only alternatives: standardized RBF kernel ridge with
alpha 2 and gamma 1/34, a 192-tree ExtraTrees regressor with minimum
leaf size 4 and max features 0.75, a climate analog estimator, and
the equal blend of those three. The analog averages the 12 nearest
source counties on standardized coordinates and physical seasonal
features, inverse-weighted by distance plus 0.5. Use source-only
standardization and fixed seed 731. Cross each weather forecast with
the four same image forecasts. Also screen a plus-one ensemble weather
expert defined as the equal blend of the new three-learner ensemble
and the original weather CatBoost. No new imagery or target data are
used. No router is fitted in this follow-up.

This second design uses known development diagnostics and must remain
exploratory. A pass only binds a candidate to the already registered
fresh-state plan. Keep the first screen unchanged and keep every fresh
and reserve outcome sealed.
