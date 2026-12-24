# GeoShift small development pilot — verified aggregate

**25 December 2026 IST. Development/engineering only.** No confirmatory or prospective claim. The 100-record manual audit and confirmatory lock remain incomplete. This is an initial reproducibility and leakage-control exercise, not evidence for multimodal benefit on its own.

## Source cohort and recovery

Official DGFiP/Etalab [geocoded DVF data](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees), 2024 Tabular API resource e7421d40-c719-459c-a942-38d3a0a23fdf. Whole-commune, address-free filtered exports, pinned city codes and year. A 16 MiB per-export limit constrained acquisition. For a deterministic capped sample after grouping and eligibility, whole-resource exact mutation lookups used only identifiers/classification with no price columns. The sequence timed out on a Bordeaux look-up; deterministically reconstructed the logged all-pass Nantes/Toulouse subsets from matching private cached exports and exact row counts. Original HTTP headers and per-audit timestamps were not retained on that interrupted run. Bordeaux not used in scoring.

| Development commune | Official source rows | Grouped mutations | Isolated eligible house sales before audit | Repeated parcel removals | Metadata-audited retained | Coarse diagnostic 2-km cells |
|---|---:|---:|---:|---:|---:|---:|
| Nantes | 12,883 | 5,794 | 482 | 18 | 24 | 12 |
| Toulouse | 22,594 | 9,975 | 491 | 17 | 24 | 15 |

Major group exclusions: multirow/bundled/ambiguous mutation (3,620 Nantes, 7,234 Toulouse), non-house (1,516, 1,919), nonstandard sale (171, 330), invalid/missing required fields (5, 1). All 48 reproduced candidate samples passed automated cardinality screening; this does not imply a completed manual audit, property ground-truth verification or unbiased coverage. 2024 exact communes, not official metro polygons. The eligibility bands, conservative one-row group requirement and cap limit external validity; 2-km cells are a diagnostic, not an inferential effective-block count.

| Public source response fingerprint | Decompressed bytes | SHA-256 |
|---|---:|---|
| Nantes 2024 permitted columns | 1,551,231 | 676c951cb9d6ae0a6ff41878df8cfe6bd997628c0e7ad45649a33256553d481e |
| Toulouse 2024 permitted columns | 2,711,444 | c5ad8e50f715d5b124b146a498a47666eb50883e9630a9d1bc17a445e99db479 |

## CPU baseline: leave-one-development-commune-out

CatBoost 1.2.8 CPU, 120 iterations, depth 3, learning rate 0.05, MAE loss, seed 1729, fixed no-tuning model budget. Anchor uses structure (area/rooms), coordinates and t0 month encoding; t0 is retrospective closing −7 calendar days. DVF structural variables are unverified as-of-time proxies; no comparables. Sale ID, parcel, closing date and realized price prohibited as predictors. Each direction uses one city to fit and another to score. Coarse 10 km cross-holdout distance guard and parcel disjointness passed. Outcome is natural-log price. Secondary EUR MAE uses exp without bias correction.

| Development held-out commune | Source median log MAE | Coordinates + t0 | Structure + coordinates + t0 |
|---|---:|---:|---:|
| Nantes | 0.31762 | 0.26630 | 0.23779 |
| Toulouse | 0.38045 | 0.39156 | 0.34721 |
| Equally weighted city-macro | 0.34904 | 0.32893 | 0.29250 |
| Secondary macro EUR MAE | €143,760 | €137,288 | €122,605 |

Aggregate signal: structural + geographic improved MAE against reference in both observed directions, but tiny samples and two development communes do not support any confirmatory superiority/transfer claim, confidence interval or extrapolation. Coordinates + retrospective month alone worsened relative to median on Toulouse. No gate/selector fit, no final-city cutoff tuning.

## Local RTX runtime checks

Under supported local host runtime, RTX 3050 6 GiB and driver 620.73.04. Default isolated task shell does not expose NVIDIA devices; no driver/system changes. Genuine CatBoost CUDA fits, three iterations, finite **in-sample engineering** outputs; no CNN/vision encoder and no GPU-derived comparison claim.

| Input | Samples | Elapsed | Peak observed device temp | Minimum observed device free memory | Scope |
|---|---:|---:|---:|---:|---|
| Synthetic four-band chip summaries | 32 | 1.64 s | 39.62 °C | 5,041 MiB | CUDA plumbing only |
| Real audited Nantes tabular rows | 24 | 1.63 s | 43.16 °C | 5,727 MiB | Real-data CUDA plumbing only |

Memory readings are sampled device-wide free memory, not measured process peak or controlled runtime benchmarks.

## Reproduction and limitations

CPU code HEAD at execution: 83bd66d9d4bd57cd6517248ec3287aa2126cb8c0. Private input manifest SHA-256 bc42471d9ad7867d4bc8bd34d8a8a5cfb74a3bf64edf0b4e7ba39d774c2e4baa; aggregate private score manifest SHA-256 f4a7de97edddf4fa9a8f9b0d3f31f6c9f65be29fd594f399a0b640a6402915ba. uv.lock pins versions; raw response, row data, price/coordinate pairs, IDs, scene-linked chips and models remain outside Git. Run the approved acquisition and private scoring entrypoints on the owner machine, rather than releasing a record-level reproducibility artifact. A separately verified imagery stage may amend this aggregate report; this tabular result does not depend on it. No matched image score or learned gate is claimed here.
