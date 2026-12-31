# Nested routing comparison on the six-state crop development cohort

The prospective complete-permutation gate failed. The separate partial
matching sensitivity showed a fusion gain over its placebo on this
retrospective cohort. Use the same held-state 2024 folds for a downstream
diagnostic only. Preserve the failed gate. This is not a confirmatory
test and no outcomes from the four reserve states enter the study.

Use the exact CatBoost weather and fusion predictions from the dated
attrition study as outer experts. On each outer training set, fit the same
two learners again with an additional whole-state holdout and a 40 km
embargo against all frozen polygons in that inner state. The inner
weather learner uses all outcome-observed rows and the fusion learner
uses eligible rows. Fit policies only to paired inner predictions and
their absolute losses. All candidate routes use the common weather
fallback whenever the imagery is ineligible.

Compare always weather, always fuse, fusion below the source median
absolute expert disagreement, acquisition-quality-only Ridge, full gain
Ridge, and the Mao et al. two-expert cost-sensitive logistic surrogate.
Use source-only standardization, Ridge alpha 10, logistic C 0.1 and fixed
thresholds of positive predicted gain and probability above 0.5. The
full policies see weather, acquisition quality, vegetation features,
the two expert predictions and signed and absolute disagreement.
The quality-only router sees only native geographic coordinates and
acquisition quality. The Mao objective uses two weighted copies of a
source row, with fusion loss weighting the weather action and weather
loss weighting the fusion action. No theorem for bounded losses is
claimed for this adaptation.

Report routing fraction, all-target state-macro MAE, state results,
fixed-fit conditional paired intervals and the best-of-two oracle. The
candidate full gain route only warrants future evaluation if it beats
always fuse and Mao and improves over always fuse in at least five
held-out states. The identities of the compared policies are fixed
before reading any routing scores.

[Mao, Mohri and Zhong, ICML 2024](https://proceedings.mlr.press/v235/mao24d.html)
