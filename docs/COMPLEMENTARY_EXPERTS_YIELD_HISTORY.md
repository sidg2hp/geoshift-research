# Development screen with historical county yields

Use 2017–2021 county corn grain yields as a pre-season productivity
signal. County yield history reflects persistent differences such as
soil, irrigation and management. The existing experts use current
weather and canopy data. Use the CropNet NASS survey tables from
revision `3087fcfbd17045f88c846797398939b044f496a8`, published on
February 25, 2024, ahead of the July 25 forecast cutoff. The archive
contains a retrospective edition of the older surveys. Read only
registered county keys and exclude the reserve states at input.

For counties with at least three numeric historical yields, compute
the median as the productivity level. The first expert adds the median
of source training yields minus their county productivity levels.
The second adds a standardized Ridge correction with alpha 10, trained
on those same deviations using the 16 existing physical weather
summaries. Each fit learns its correction from source counties only.
Both experts use the incumbent weather model for counties without
three historical values. No held county's 2022–2024 yield enters its
expert forecast. Historical same-county data are deliberately available
as forecast inputs, so this tests geographic transfer with historical
covariates. Claims about target geography with no yield history require
separate evidence.

Cross the two anchor forecasts with the independently trained incumbent
and canopy imagery forecasts. Use the same six forward held-state
development folds, release cutoff, polygon embargo, imagery QA and
outcome denominator as in the previous screen. Reuse the frozen imagery
forecasts and incumbent reference. Report per-fold history availability,
equal-state MAE and oracle headroom under the original development gate.
Rank qualifying pairs by always-fuse MAE, oracle MAE and pair name.
Freeze model and data receipts before scoring. Fit no router before
the development selection.

If a pair qualifies, bind it and this addendum to the existing four-state
fresh preregistration and take the historical snapshot only to the
frozen roster. Interpret its weather arm as the selected image-independent
history-based forecast. The earlier protocol's cutoff, geography, QA,
support, matched always-fuse and Mao comparisons, fixed routing
hyperparameters and acceptance criteria apply. Require the stated joint
image support even if every eligible outcome is observed before opening
fresh outcomes. Lock all predictions and the analysis before outcome
access. With zero qualifying pairs, leave the fresh test and original
Indiana, Kansas, Kentucky and Michigan reserve outcomes sealed.

[Pinned historical archive](https://huggingface.co/datasets/CropNet/CropNet/tree/3087fcfbd17045f88c846797398939b044f496a8/USDA%20Crop%20Dataset/Corn)
