# Same-location aerial vintage control

This development sensitivity compares the already scored 2021–2023
IGN imagery to the official 2016–2020 archive on the same 48 audited
sales. Freeze the following rules before downloading older pilot tiles
or scoring any older property chips. This cohort informed the choice
of control and cannot establish confirmatory performance.

- Request only the same fixed public 2 km, 4 m Lambert-93 tiles. Join
  the old and recent images locally on the identical 128 m footprint.
  The older graph inventory is count-complete for every requested tile.
  Cross-check feature IDs, dates and departments against exact projected
  WFS geometry fetched once per ID. Require a continuous polygon union
  covering the whole chip, an old upper date bound before the recent
  upper date bound and before the sale, and 99% common valid pixels.
  Attribute dates bound the contributing pixels conservatively. Report
  acquisition season and vintage gaps and distinguish capture before sale
  from historical publication of the exact rendered asset.
- Allow up to 64 MiB of raster and graph inventory response reservations
  at the prior per-object caps. Allow at most 32 distinct geometry requests
  with 16 MiB compressed per feature and a 128 MiB aggregate wire cap.
  Preserve complete receipts and any missing-support or integrity failures.
  A missing geometry leaves affected chips unverified. Require at least
  12 paired chips per commune and five distinct 2 km cells per commune
  before computing a restricted comparison. Report complete-cohort
  coverage and reasons for any missing pairs.
- On admitted pairs apply the same common-valid mask to both vintages
  and the same pinned frozen DINOv2 model and image preprocessing. Each
  commune holdout uses one eight-component PCA fit to the recent training
  images, applied unchanged to both vintages. Fit the same structural
  CatBoost anchor and the same fusion head separately on each image
  vintage. Repeat the matched recent-image local shuffle rule on the paired
  roster. Compare commune-macro log MAE and absolute-error differences
  between both vintages, the anchor and the recent shuffle. Record
  paired public-cell resampling dispersion as descriptive for these
  fixed cities and fits.
- A recent-image advantage over the older image alone can reflect season,
  sensor or rendering. Only advance the recency hypothesis if the recent
  arm also beats the anchor and matched shuffle in macro MAE and improves
  against the older archive in at least two of three communes. A pass
  motivates a fresh held-geography study with acquisition controls. It
  does not open the routing or confirmatory gate.
