# CropNet development shift and placebo checks

Use the frozen development panel and the pilot's fixed model budget. The
primary pilot holds out whole states. Add a stricter sensitivity predicting
2022 in a held-out state with data only from the other states in 2020. Fit
the same weather anchor and image fusion without model or feature tuning.
Report the paired changes per state and the state macro. Do not reuse these
development outcomes as confirmatory evidence.

In both cases construct 16 alternative local image swaps using seed 1729.
Match within state-year only, forbid donors with less than 20 km between
weather-grid mean centers, and minimize a cost equal to centroid distance
plus independent uniform jitter from 0 to 150 km. This distance is a
donor matching heuristic, not a claim of disjoint image supports. Use each
assignment for both training and evaluation to retain the same group-level
features. Compare the true-image score with the distribution of swap scores.
Do not infer randomization-test probabilities from these assignments.

Report per-observation directions and the all-knowing best-of-two
anchor/fusion diagnostic independently from deployable scores. The oracle
diagnoses opportunity only. Reliable router generalization and
quality-versus-usefulness claims require a newly separated design and
audited local quality signals.
