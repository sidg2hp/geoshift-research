# Aerial development results

## Coverage and provenance

The registered pilot joined 31 public IGN 2 km Lambert-93 raster tiles
to the 48 previously audited sales locally. All 48 chips passed the fixed
99% valid pixel threshold. There were 8, 8, and 11 occupied public cells
in Bordeaux, Nantes, and Toulouse, respectively. The imagery transfer
was 20,472,554 PNG bytes and 14,243 graph-attribute bytes.

The three independent public reference tiles had complete continuous
flight-polygon coverage in EPSG:2154. Their latest graph dates were
2021-09-12, 2022-07-05, and 2022-07-21 for Bordeaux, Nantes, and Toulouse.
The off-footprint control had no graph record and returned white RGB
fill. The validity mask excluded that fill. The SHAPE-ZIP endpoint works
with the uppercase format name, although the Nantes reference response
alone was 10,267,542 bytes.

The three archived public polygon receipts contained eight unique
features. A supplemental resource-ID query fetched the ninth in 965,523
compressed bytes. Replaying the nine polygons against all 48 fixed chips
verified full continuous footprint coverage and pre-cutoff graph dates
for every chip. The geometry receipt was checked against the complete
attribute-only graph for each overlapping public tile. Exact historical
public availability of the rendered WMS tiles remains unverified.

## Paired development accuracy

Each fold excluded an entire commune. All methods used the same eligible
sales and the same frozen CatBoost budget. Log MAE is lower when better.

| Method | Bordeaux | Nantes | Toulouse | Commune macro |
|---|---:|---:|---:|---:|
| Structural + geographic anchor | 0.43678 | 0.31715 | 0.39554 | 0.38316 |
| RGB summary fusion | 0.44158 | 0.36537 | 0.34439 | 0.38378 |
| RGB matched image shuffle | 0.44507 | 0.30659 | 0.27635 | 0.34267 |
| Frozen DINOv2 fusion | 0.42744 | 0.30409 | 0.35237 | 0.36130 |
| Frozen DINOv2 matched image shuffle | 0.45567 | 0.30688 | 0.30013 | 0.35423 |

The RGB summary model missed the anchor on macro MAE. In the follow-up
frozen encoder sensitivity, real fusion improved 27 rows and degraded
21. It lowered macro MAE by 5.70% against the anchor and improved all
three communes. It still lost to the prespecified matched image shuffle
on macro MAE. The predeclared requirement to beat both comparators was
therefore unmet. Even when an image representation helps, this sample
cannot establish that the transaction's *own* image carries predictive
information beyond a geographically matched alternative.

An additional sensitivity used 32 distinct prespecified jittered
within-commune assignments. The macro median was 0.36854, ranging from
0.34037 to 0.40887, and 11 of 32 had lower error than real fusion.
Sensitivity differed by commune. Real fusion was beaten by 16, 2, and
22 placebo assignments in Bordeaux, Nantes, and Toulouse, respectively.
This describes model and control variability. The assignments preserve
matching constraints and are not an exchangeable randomization test.

The results justify an independent evaluation only. Keep housing routing
on hold. The direct next empirical check is the separate nominal-window
CropNet pilot. If that task also lacks a robust advantage over geographic
placebos, reassess the evidence for a gain-routing paper before opening
any final labels.

## Replay

From a local research checkout with the verified private inputs, use
`python -m geoshift.aerial_pilot summarize` for the paired RGB analysis and
`python -m geoshift.aerial_footprints` with the four saved gzip graph
receipts for the full-footprint audit. The encoder experiment used
`torch==2.8.0+cpu`, `transformers==4.57.1`, and `safetensors==0.6.2`.
Use the local checkpoint at the hash specified in the sensitivity
protocol. The encoder command writes a one-invocation registration before
scoring. The saved embedding table permits offline score replay without
rerunning the encoder. Replay reproduced every fold and diagnostic
exactly on the development machine.

For sample planning, I replayed paired errors and resampled public 2 km
cells within each fixed development commune 4,000 times. The realized
anchor-minus-real contrast was 0.02185 log MAE and its resampling SD was
0.02127. The matched shuffle-minus-real contrast was −0.00708 and its
resampling SD was 0.02241. These describe variability conditional on this
pilot and its fixed fits. They do not cover model refitting, generalization
to different cities or a post-selection interval. Those uncertainties
matter more than the small observed real-versus-shuffle difference when
sizing an independent housing test.

## Same-place historical control feasibility

I also checked the official 2016–2020 raster and corresponding graph at
the same three public reference lattice cells. Their most recent graph
dates were 2018-06-25 in Bordeaux, 2020-06-22 in Nantes and 2019-06-29 in
Toulouse. Co-valid fractions with the 2021–2023 raster were 99.9992%,
99.9788% and 100%, respectively. The mean absolute RGB differences over
co-valid pixels were 30.34, 36.23 and 18.54 on the 0–255 scale. These
differences combine landscape, acquisition and rendering changes.
This feasibility check preceded the paired property-chip run below.

This source permits a stronger housing falsification control: fuse the
same frozen representation of an older image at the *same* coordinates
and extent. It preserves location and much stable local context. A
recent-image advantage over this control would address time-specific
evidence, while a similar result leaves stable neighborhood evidence
and acquisition differences as explanations. The next study must
record imagery age, source/rendering differences, and coverage across
both vintages before comparing models.

The subsequent [registered temporal control](AERIAL_TEMPORAL_CONTROL.md)
uses the same 31 fixed public tiles. The older inventory endpoint omits a
CRS declaration when only attributes are requested. A separate geometry
request still must declare EPSG:2154. IGN's older geometry field is `geom`,
as verified by `DescribeFeatureType`. The two initial source attempts are
retained locally. The corrected run reuses all 31 approved raster and
inventory receipts from the second attempt, with the originally defined
chip, date and geometry checks.

## Registered same-location readout

All 48 sales had verified older and recent pre-sale footprints and at least
99% common valid pixels. Fourteen geometry receipts covered 31 fixed tiles.
The paired roster spanned 8, 8 and 10 public grid cells in Bordeaux, Nantes
and Toulouse. The older flights were in June. The recent flights were in
September in Bordeaux and July in Nantes and Toulouse. Median time from the
conservative flight upper bound to the feature cutoff was 2,189 versus 1,014
days in Bordeaux, 1,463 versus 720 in Nantes and 1,822 versus 704 in Toulouse.

| Input | Bordeaux log MAE | Nantes log MAE | Toulouse log MAE | Macro log MAE |
|---|---:|---:|---:|---:|
| Structural anchor | 0.43678 | 0.31715 | 0.39554 | 0.38316 |
| Older imagery at the same location | 0.42120 | 0.38388 | 0.29660 | 0.36723 |
| Recent imagery at the same location | 0.42744 | 0.30409 | 0.35237 | 0.36130 |
| Prespecified matched shuffle | 0.45567 | 0.30688 | 0.30013 | 0.35423 |

Recent imagery beat the older same-location control only in Nantes. Its
macro improvement over older imagery was 0.00593 log MAE, with paired
fixed-fit block resampling SD 0.02118. The matched shuffle was 0.00708
better than the recent assignment overall. The conjunctive recency gate
failed, so this housing benchmark does not justify scaling a recency or
routing claim. Season and acquisition differences remain plausible in
addition to stable neighborhood context. These are development results.

The 31 older rasters used 20,023,226 bytes, the inventory 22,002 bytes and
the polygons 37,218,012 bytes. The receipts and exact predictions are local
under `aerial-temporal-v1`. Offline `geoshift.aerial_temporal_score --replay`
reproduced the saved predictions and aggregate results exactly.
