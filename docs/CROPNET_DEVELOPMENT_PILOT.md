# CropNet corn development pilot

This is an exploratory independent data setting for the optional-visual-
modality question. Use the official CropNet repository revision
`1dcfbe99d49910bd108b27ec0ca9b2b309a2be7e` under its research-only terms.
Keep all downloaded and derived materials local. The nominal information
cutoff is July 15 in each target year. CropNet documents retrospective
Sentinel-Hub selection of a recent usable acquisition, but the packaged
HDF5 attributes do not verify actual contributing capture dates. Treat
this as an archive-window sensitivity using only the Q2 shard and its
May 15 and June 15 nominal keys. Daily weather is limited to April through
June. Neither historical public availability nor a verified operational
prediction is claimed. Stronger timing claims require source scenes or
capture logs.

Use IA, IL, NE and OH in 2020 and 2022 only. Sample at most 12 counties per
state-year by a fixed, salted hash of FIPS among those with positive county
corn grain yield, complete daily weather, and both image keys. The
screen uses label availability and positivity but does not rank on yield.
Freeze exact file paths and sizes prior to acquisition. The main unit is
a county-year and the outcome is USDA bushels per acre. Train and score
one held-out state at a time. Never fit preprocessing or the regressor on
that state's outcomes or input distribution.

- Anchor is mean and standard deviation of complete days by month for
  temperature, precipitation, humidity, radiation and vapor pressure
  deficit, computed by weighting county days equally, plus grid-center
  latitude and longitude and crop year. Exclude production, yield history,
  monthly HRRR records and after-June observations.
- Visual features are RGB channel means and standard deviations of the
  order-central grid at each of the two packaged image keys. Treat colors
  as rendered values rather than raw reflectance or calibrated NDVI.
  Use the same frozen 120-tree CatBoost capacity for anchor, true fusion,
  and fusion with images permuted to the next county in a deterministic
  spatial order within each state-year.
- Require at least eight complete observations in every state-year, a
  unique county-year key, paired holdout predictions and no overlap of
  counties across the train/test states. Report MAE in native units for
  each state and their macro mean. Use the same frozen panel for all
  models. This is a directional diagnostic, with no population claim
  or post-hoc parameter selection.
- Bound the acquisition to 24 monthly CSVs at up to 12 MiB each, two
  labels at up to 1 MiB each, and eight HDF5 shards via up to 16 MiB of
  reserved requests each. Read at most two shards concurrently, reject
  whole-object responses for HDF5, and retain exact byte receipt hashes.
  The outer process cap is 1,800 seconds. Missing source support is
  recorded without another crop, state, year, or imagery slice fallback.
