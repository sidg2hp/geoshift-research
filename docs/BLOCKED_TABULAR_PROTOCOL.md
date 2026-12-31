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

## Completed developmental engineering result (25 December)

| Backend | Median macro | Coordinates/date macro | Structural macro | Paired structural minus median macro |
|---|---:|---:|---:|---:|
| CPU | 0.36693 | 0.41720 | 0.32382 | -0.04311 |
| RTX 3050 | 0.36693 | 0.40386 | 0.35659 | -0.01035 |

| Held-out city | Cells | CPU paired delta [one-cell deletion min, max] | RTX 3050 paired delta [one-cell deletion min, max] |
|---|---:|---:|---:|
| Bordeaux | 9 | -0.09896 [-0.13868, -0.04550] | -0.05283 [-0.08177, -0.00925] |
| Nantes | 13 | +0.06620 [+0.04207, +0.10762] | +0.11772 [+0.08970, +0.16535] |
| Toulouse | 16 | -0.09658 [-0.11968, -0.07874] | -0.09593 [-0.12050, -0.07954] |

Signs held under these single-cell deletions: the structural model beat the
median in Bordeaux and Toulouse and lost in Nantes. This is a descriptive
development check, not independent validation or a tuned method comparison.
Both bounded commands finished with finite predictions and host-computed MAE.
The GPU backend emitted a metric-period warning about MAE; no in-training
GPU metric, CPU/GPU equivalence, or backend speed comparison is claimed.
Protocol source commit: `dab3e9d`.
