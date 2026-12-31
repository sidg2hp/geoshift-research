# Aerial placebo stability check

This post-pilot diagnostic asks whether the conditional scene assignment
matters when comparing the frozen aerial encoder against equally structured
within-city donor swaps. It follows the known result that the primary
placebo beat real imagery on macro MAE. It cannot overturn the failed
prospective encoder gate or serve as a confirmatory randomization test.

Keep the same 48 rows, embeddings, CatBoost settings, grouped folds and
eight-component source-only PCA. Generate 32 assignments before scoring
using NumPy's default generator with seed 1729. Forbid donors within 200 m
and require the same maximum-flight year as before. On admissible edges,
minimize total distance in meters plus 10 times the absolute day gap plus
independent uniform jitter on [0, 1500) meters. Retain all assignments,
including duplicates if they occur. Report the median and range of
macro MAE, the number with MAE below real fusion, the number of distinct
assignments, and the same controls by commune. These ranks are descriptive.
