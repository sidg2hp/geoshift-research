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

## Separate expanded, preregistered development-only tabular check

Executed after the small-pilot report, using the separately preregistered expansion procedure. No new source export, no final/calibration outcome, no imagery in this evaluation, and no change to the fixed CatBoost hyperparameters. From the same cached 2024 files, verified 96 unique eligible sale rows: 48 prior exact attestations and 48 new metadata-only full-resource cardinality queries across the three approved communes. Checkpointed batches had no unresolved requests at completion and no quarantined candidates in these 96. Automated cardinality checks still do not replace the manual audit.

| Held-out development commune | Sales | Coarse 2-km cells | Source median log MAE | Coordinates + t0 log MAE | Structure + coordinates + t0 log MAE |
|---|---:|---:|---:|---:|---:|
| Bordeaux | 32 | 9 | 0.52747 | 0.52536 | 0.41932 |
| Nantes | 32 | 13 | 0.32735 | 0.42211 | 0.35795 |
| Toulouse | 32 | 16 | 0.37599 | 0.39446 | 0.29696 |
| Equally weighted city-macro | 96 | not pooled | 0.41027 | 0.44731 | 0.35807 |
| Secondary macro EUR MAE | — | — | €198,348 | €214,672 | €179,640 |

The coordinate/date-only comparator **worsened** relative to training-source median on this macro metric. The structural anchor helps on average but loses to the median in Nantes; this is an observed heterogeneous result, not confirmed transportability. These data overlap the small pilot, so they are not an independent replication. Separate CIs/effective-block analysis and a locked independent geography are needed for confirmatory claims. No learned selector: the three already-used development communes cannot independently support nested geographically honest base/gate fitting, separate calibration and a meaningful untouched evaluation here.

Bordeaux filtered archive: 11,680 source rows; 5,461 grouped mutations; 542 accepted isolated houses before exact mutation audits (3 repeat parcels later removed); 1,420,111 decompressed bytes, SHA-256 254110854b131b1af09909df3cd75a4461945a34a99b9bd4d328c237ba1b6d25. Expanded CPU HEAD 882bd8075b448130e973d486c86015d48da9b51a; input manifest SHA-256 b810730b71c1b03d9d11d54df931b2d80ea2e79a7f6cc459abe00fe3601ed466; score manifest SHA-256 3aaa17d776f1682cab78bfd8f9b56c4b27ae0a9ae147abcc151ccc8644869b49.

## Descriptive EDA on the first 48

Rounded price quartiles (nearest €25k): Nantes €325k/€400k/€475k; Toulouse €275k/€325k/€475k. Rounded floor area quartiles (nearest 10 m²): Nantes 80/100/120; Toulouse 80/90/130. These are diagnostics of the retained cohort; aggregation does not solve selection effects from one-row, one-parcel, one-house eligibility and city sampling.

## Real Sentinel-2 engineering checkpoint (development only)

The bounded, resumable 6-per-commune engineering job (Nantes and Toulouse only) verified one real, QA-passing four-band-plus-SCL chip from Earth Search Sentinel-2 Collection 1 L2A. As of the 00:09 IST snapshot on 25 December, 1 accepted and 4 failed the fixed QA rule (7 of 12 pending; preserved terminal decisions included). The accepted case took 117.94 s and reserved 7,487,488 upstream range bytes. Two timed QA rejects took 29.86 s and 20.17 s and reserved approximately 1 MiB each. Timing is per completed attempt, not an end-to-end throughput estimate. This demonstrates the join/QA path, not adequate image coverage or image model benefit. No image score or real-image GPU fitting had occurred at this snapshot.

The initial engineering command is capped at 720 s and checkpoints each outcome. Check the existing job before running anything; do not launch concurrent writers. If stopped and still within the audit/resource budget, resume the same two-commune job from the repo root:

```sh
timeout --signal=TERM 720 .venv/bin/python -m geoshift.imagery --per-market 6
.venv/bin/python -m geoshift.eda --images
```

The private manifest is `private/dev-pilot/chip-manifest.json`; no sale coordinates, scenes or chip files are tracked. The public catalog queries use coarse city boundaries, and acquisition uses bounded range requests rather than downloading whole scenes. Retrospective sensing-time cutoffs do not establish actual historical availability. Real-image CUDA smoke requires at least 4 accepted chips spanning at least 2 development communes; the comparative image benchmark requires at least 12 and 4 coarse cells per required commune. Stop rather than relax cutoffs or QA if support is insufficient. Do not open final labels or fit the learned selector.

### Completed engineering batch; larger bounded development pass queued

The original 6×2 batch fully completed: Nantes 0 accepted and 6 fixed-QA rejects; Toulouse 3 accepted and 3 fixed-QA rejects. It reserved 29,736,960 upstream range bytes in the completed invocation. There were no unresolved transport errors in the 12 decisions. The real-image CUDA smoke correctly stopped before fitting (fewer than four accepted real chips and only one represented commune). These are selected-sale sample counts, not citywide availability estimates.

A single extension on the same 48 previously audited rows is running with `timeout --signal=TERM --kill-after=15s 3000 .venv/bin/python -m geoshift.imagery --per-market 24`. It reuses the first 12 terminal outcomes (confirmed no new range bytes for those 12), keeps the original QA and scene rules, and retains separate caps of 384 MiB for assets and 64 MiB for catalog responses. The first run's conservative planning envelope was 120 seconds per newly attempted row; 36 new rows at that rate would exceed the runtime cap, so reaching the cap is a possible and acceptable stop. No second writer should be launched. On clean stage completion, EDA, real-image CUDA smoke, and matched scoring are attempted; the latter two still fail closed on insufficient support. If the runtime cap ends the stage, the atomic manifest survives; report its aggregate snapshot before considering further work. Do not change thresholds or open other geographies to salvage coverage.

### Completed 48-sale bounded development pass (25 December, 00:52 IST)

| Commune | Attempted | Accepted | Rejected by fixed chip QA | Pending |
|---|---:|---:|---:|---:|
| Nantes | 24 | 3 | 21 | 0 |
| Toulouse | 24 | 11 | 13 | 0 |
| Total | 48 | 14 | 34 | 0 |

The 48 original development sale records were unchanged in the export, with complete key/status agreement against the final manifest and provenance agreement on accepted images. EDA and comparative scoring completed, but the paired image estimate was **not reported**: accepted rows or spatial cells fell below the preregistered support gate. Do not interpret coverage as representative of either commune. The separate two-commune tabular comparison, on all 48 development sales, had macro log MAE of 0.29250 (structure + coordinates + date), 0.32893 (coordinates + date), and 0.34904 (source median).

The RTX 3050 real-image CUDA smoke test ran 3 iterations on 14 accepted development samples in 1.36 seconds and returned finite predictions. This verifies execution only, not held-out efficacy. No final data or learned selector was used.

### Follow-up protocol: expanded-v1 imagery feasibility (before acquisition)

Use the already-audited, frozen 96 development sales (32 per commune), including
Bordeaux as development only. Reuse all 48 exact-match decisions and accepted
chips without refetch. Acquire imagery at most once in this invocation for 48
new rows: Bordeaux 32, Nantes 8, Toulouse 8. Use the same Sentinel-2 collection,
acquisition cutoff, scene order and fixed QA. Preserve the first batch; put
expanded decisions, chips, and export under the ignored `private/dev-pilot/expanded-v1/`.
Cap one invocation at 3,600 seconds, 384 MiB asset range reservations and 64 MiB
catalog reservations. On timeout or provider access/budget stop, report checkpoint
counts before considering any further acquisition. No final data or learned selector.
Do not report a paired image estimate unless every required development commune
meets the already-fixed row and spatial-cell support gate on the completed export.

```sh
timeout --signal=TERM --kill-after=15s 3600 .venv/bin/python -m geoshift.imagery --expanded-v1 --per-market 32
```

### Completed expanded-v1 feasibility (25 December, 01:12 IST)

| Development commune | Attempted | Accepted | Rejected by fixed chip QA | Pending |
|---|---:|---:|---:|---:|
| Bordeaux | 32 | 1 | 31 | 0 |
| Nantes | 32 | 3 | 29 | 0 |
| Toulouse | 32 | 13 | 19 | 0 |
| Total | 96 | 17 | 79 | 0 |

The single invocation finished with exit 0, reusing 48 prior outcomes and
reserving 59,899,030 asset range bytes for the new work. The expanded scorer
verified the full manifest/export and chip integrity, reproduced the earlier
three-city tabular macro log MAEs (0.41027 median, 0.44731 coordinates + date,
0.35807 structural + coordinates + date), and returned
`insufficient_verified_image_rows_or_spatial_cells`. No paired image estimate,
new image model training, or independent confirmation is claimed. Bordeaux and
Nantes already fail the fixed 12-image row minimum. These overlapping
development cohorts are not new evidence for model efficacy.
