# Prespecified development-only cell-balance sensitivity

Keep the existing three city-held-out folds on exactly the 96 audited sales.
No resampling, tuning, new labels, exclusion, or change in features. Fit the
same frozen 120-tree CatBoost configuration for both learned comparators and
retain the training-source median. Run CPU and RTX 3050 as separate engineering
backends, not a performance or reproducibility equivalence test. Bound each
run to 120 seconds and stop on GPU driver errors rather than substitute CPU.

Within each held-out city average absolute log errors within the existing
coarse 2-km cells, then weight cells equally. Report an equally weighted city
macro and the paired structural-minus-median error delta on identical rows.
For each city report the min/max after removing one cell from the aggregate
of the already-fitted models; these are descriptive sensitivity ranges, not
confidence intervals or a claim that cells are independent. The overlapping
cohort yields no confirmatory or independent external-validity evidence.
