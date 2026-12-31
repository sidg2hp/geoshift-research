# CropNet development-only routing experiment

The frozen 96-row CropNet panel showed a modest fusion benefit over the
weather anchor and specified geographic placebo. This experiment tests
whether the paired gain can be selected in held-out states. Use the same
nominal-window inputs and release limitations. These four states are
development states and this run does not open any confirmatory outcomes.

For each outer held-out state, build the ordinary weather and RGB-feature
CatBoost experts on the other three states. To train the routing policies,
create paired out-of-state predictions on those three source states. Each
inner pair is predicted by experts trained on the other two sources only.
Fit the source scalers and policies on those out-of-fold results. Predict
the untouched outer state with experts fitted to all three sources.
Identical expert pairs and losses are used for every policy. Inner and
outer expert training sizes differ, so report this as a development
check with possible score shift.

Compare weather only, always fuse, fusion only below the source median of
absolute expert disagreement, context-only gain regression, full gain
regression, and the two-expert logistic loss of Mao et al.'s equation (7)
adapted to absolute regression costs. The logistic method fits two
weighted copies of each inner row, with the fusion cost weighting the
anchor action and the anchor cost weighting the fusion action. This
matches the specified surrogate and does not transfer a bounded-loss
generalization theorem to these losses.

Use fixed scaled ridge (alpha 10, positive predicted gain chooses
fusion) and fixed logistic regression (C=0.1, threshold 0.5). The context
gate sees latitude, longitude and year. Full gates see the common
weather/visual summaries and both expert predictions, signed and
absolute disagreement. No threshold fitting from outer-state losses.
Compare the state-macro MAE, every state, routing frequency and the
best-of-two oracle. Images are already available to the full gates, so
this estimates post-acquisition selection only. A positive result is
exploratory and needs geographically disjoint independent evaluation.

[Regression with Multi-Expert Deferral](https://arxiv.org/html/2403.19494#S4)
