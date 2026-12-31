# CropNet development results

The first source attempt ended at its 1,800-second outer cap without a
complete state-year receipt. The registered recovery used the same files,
capped requests, and deterministic county rule. It completed all eight
state-years with twelve county-years each. It verified the weather and
label CSVs locally, recorded the exact accepted HDF5 byte-range hashes,
and reproduced the aggregate scores in the original registered order.
No CropNet data or derived rows were redistributed.

## Incremental visual value

Values below are mean absolute error in bushels per acre. Macro means
weight states equally. These are development results on archive windows
with nominal image keys. Neither original capture dates nor operational
availability of each RGB view were verified.

| Held-out state | Weather anchor | True visual fusion | Prespecified image swap |
|---|---:|---:|---:|
| Iowa | 15.73 | 14.30 | 15.60 |
| Illinois | 24.55 | 21.75 | 22.10 |
| Nebraska | 29.39 | 29.17 | 28.84 |
| Ohio | 15.38 | 16.28 | 17.03 |
| **State macro** | **21.26** | **20.38** | **20.89** |

True fusion lowered state-macro error by 4.17% relative to the anchor and
had 55 improved and 41 worsened case predictions. Five of sixteen local
matched swaps still beat true fusion. In the stricter test that predicted
2022 in an unseen state with 2020 data from the other three, anchor and
fusion MAE were 28.71 and 27.48. Four of sixteen alternative swaps beat
true fusion and their median was 28.07. These are sensitivity diagnostics
over fixed development states, not randomization-test probabilities or
evidence of population-level transport.

## Selection under geographic shift

The nested policy run used inner held-out states to form honest
training gains and an outer held-out state to score all policies.
The policies shared the same expert predictions. The out-of-fold experts
trained on two source states and the outer experts trained on three.

| Policy | State-macro MAE |
|---|---:|
| Always fuse | 20.38 |
| Weather anchor | 21.26 |
| Low-disagreement switch | 21.15 |
| Context-only gain | 21.27 |
| Full gain regression | 21.60 |
| Two-expert logistic deferral | 21.59 |
| Label-aware best-of-two oracle | 18.78 |

None of the learned policies improved on always fusing. The oracle is a
diagnostic upper opportunity, not a deployable result. It indicates that
conditional losses vary even where fixed averaging is competitive. This
does not show that cross-geography selection can learn the difference.
The first crop test suggests a visual opportunity worth testing with
better provenance and more states, while the two-expert routing claim
remains unsupported. A future confirmatory split and timing ledger must
be frozen before any new test outcomes.

[CropNet source and use terms](https://huggingface.co/datasets/CropNet/CropNet)
· [Direct regression deferral baseline](https://proceedings.mlr.press/v235/mao24d.html)

The successful recovery reserved 66,453,504 HDF5 range bytes and
verified 182,826,220 bytes across 24 daily/monthly weather CSVs and
two annual label files. Exact raster-range byte use in the aborted
attempt was not recorded.
