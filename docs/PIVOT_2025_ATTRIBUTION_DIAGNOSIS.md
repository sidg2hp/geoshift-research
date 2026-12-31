# Why aligned imagery lost in the 2025 follow-up

The analysis below is post-hoc. It reuses the 58 matched, observed
counties and the original training rows, weather, QA and donor maps.
Both diagonal model fits reproduced the preregistered scores.
No other target or reserve outcomes were accessed.

## Coverage did not explain the loss

Changing the early window from day 145 to 161 increased eligible
counties from 33 to 80 and matches from 22 to 72. On the fixed 2025
scored sample, aligned imagery was worse than its matched placebo
on 37 of 58 counties and in nine of ten states.

Of these scored counties, 38 became QA-eligible under day 161.
Aligned imagery was worse than the placebo by 3.79 bu/acre in this
subset. Among the 20 counties that passed QA with either early window,
it was worse by 2.68. The subsets cover different states and are
averaged separately with equal state weights. They rule out a loss
confined to the newly eligible counties. The sample Spearman
correlation between common support and the aligned-minus-placebo
loss was 0.02 in the operational track, conditional on having already
passed QA. The day-145 run never cleared the match gate, so the
study supplies no scored day-145 versus day-161 accuracy comparison.

## The learned imagery adjustment transferred poorly

Reconstruct both Ridge fits on the exact 165 matched source yields.
Swap just the imagery input on the target side of each fitted model.
In both cases, keep each recipient's historical yield, weather and
QA unchanged. Scores below are equal-state MAE in bu/acre.

| Operational Ridge fit | Own target imagery | Matched donor target imagery |
|---|---:|---:|
| Trained with aligned source imagery | 26.06 | 25.93 |
| Trained with donor source imagery | 23.99 | 22.98 |

Holding the aligned fit fixed, substituting the donor moved MAE by
0.13. Averaging the two possible paths across the table, changing
the fitted model accounts for 2.51 bu/acre of the 3.08 gap, and
changing the target image accounts for 0.57. This is a descriptive
decomposition. The two fits can also place different weights on
weather, history and QA.

Compared with the recipient-only forecast, the aligned model moved
the estimate away from the observed yield on 31 of 58 counties.
Four further revisions moved toward the yield and overshot enough
to increase error. Those 35 revisions added 4.99 bu/acre to
equal-state MAE, partly offset by a 2.77 reduction from the other
23, for a net penalty of 2.22. In a fixed-fit check, replacing
all 15 optical inputs with their source-training means lowered
aligned MAE from 26.06 to 21.63. This removes the centered optical
term while holding all other fitted terms fixed. It places the
observed penalty in the use of county-specific image variation by
this fitted model. It is a diagnostic, with no claim that the
centered-input model has independent predictive value.

The retrospective track shows the same pattern. Its aligned fit
scores 37.66 with own target imagery and 37.95 with donor imagery.
Its donor-trained fit scores 30.51 and 29.94, respectively. The
matched design and fixed-model checks isolate how forecast errors
changed in this pipeline. They do not identify a biological cause
or establish a failure for crop-masked imagery, other learners, or
other years. The result uses a single registered donor permutation
and fixed target states.

Replay using `PYTHONPATH=src .venv/bin/python -m geoshift.modis_pivot_2025_diagnosis`.
[Preregistered results](PIVOT_2025_ALTERNATIVE_WINDOW_RESULTS.md)
· [Updated paper claim](PAPER_MAIN_CLAIM.md)
