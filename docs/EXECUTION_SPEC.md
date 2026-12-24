# Execution and experiment specification

Companion to [Research protocol](RESEARCH_PROTOCOL.md). This document names planned modules and tests; nothing below has been implemented or run. All defaults are candidates until the relevant gate is approved.

## A. Interfaces and implementation order

| Order | Planned component | Output and required checks |
|---|---|---|
| 1 | `doctor`, environment lock, source registry | OS, GPU/driver/VRAM, RAM/disk, CUDA availability and framework version; no secrets or physical machine identifiers in logs. Pin platform-compatible dependencies once selected. |
| 2 | `ingest_sales`, `validate_sales` | Immutable source checksums; typed canonical sale table; excluded rows have explicit reason codes; documented one-to-one/one-to-many integrity contract. |
| 3 | `catalog_scenes`, `sample_chips` | Candidate STAC records and deterministic selection; mask, timestamps, projected footprint, asset/version IDs; record timeout, no scene, corrupt asset, invalid geometry or valid scene separately. |
| 4 | `build_manifest`, `make_splits`, `audit_eda` | Private joins plus versioned split membership and exclusions; filter attrition, safe summaries and report; actual geometry overlap check, not only group IDs. |
| 5 | `extract_features` | Spectral summaries and one cached EO embedding; preprocessing and weights hashes; deterministic mapping to chip ID; several hand-inspected chips. |
| 6 | `fit_baselines`, `predict_oof` | Same eligible rows across comparable policies; OOF predictions and lineage sidecars. CPU first for tree baselines, GPU only when benchmarked and feasible. |
| 7 | `fit_gain_gate`, `evaluate_policy` | Versioned paired gains, frozen selector, thresholds, per-example actions, evaluated outcomes; test labels join only in the evaluator. |
| 8 | `stress_test`, `transfer_cropnet` | Locked test suite for natural/synthetic conditions and cross-task transfer. Separate provenance and configs; shared evaluator contract. |
| 9 | `make_tables`, `make_figures` | Rebuild exact reported figures and statistics from read-only result records; only vetted aggregates leave protected storage. |

Future layout: `src/geoshift/` for the package; `configs/` for environment, sources, splits, models and experiments; `tests/` for synthetic fixtures and invariant checks; `docs/` for decisions and evidence. Treat these names as planned, not initialized. Do not add stub implementations in the planning commit.

## B. Minimum schemas and split invariants

- **Sale table:** source vintage and raw row linkage, transaction key, parcel-group key, metro ID, geometry source/precision/CRS, sale date, target and currency, masks for features known at inference, exclusion reason code. No names or addresses in training exports. Keep any source-level identifiers separate and private; hashing alone is not anonymization.
- **Scene table:** collection, scene ID and asset keys, sensing timestamp in UTC, publication time if available, provider processing baseline, grid and bounds, effective native resolution, asset checksum/ETag if available, mask bands and cloud classes, lineage. Asset coordinates and tile IDs are private if linkable.
- **Join table:** sale key, canonical chip key, primary vs alternative view, image availability reason, time lag, chip valid/cloud/shadow/snow fractions, catalog candidate count, any resampling and nearest-building assumptions. Prefer metre-based footprints and explicit axes; validate across UTM boundaries if they arise.
- **Split table:** scenario and version, record/group key, outer/inner fold, role, exclusion reason, time boundary, seed and manifest hash. Image variants inherit sale split; separate scene sensitivity uses its own named scenario. Entity and footprint embargo apply in geographic splits; temporal known-parcel overlap is permitted only in its explicitly named repeat-sale scenario.
- **Prediction table:** run ID, split role, sample key, method, availability, predicted log price, route, predicted gain, provenance for target-free features and fit groups. Labels live separately; scoring joins after outputs are frozen. Report filtering differences if a method fails to produce predictions; don’t quietly score a subset.

**Tests required before real data:** multiparcel/multiunit sale at full bundled price; repeated parcel across release vintages; duplicated exact scene-chip; spatially overlapping chips across folds; sale/imagery on the cutoff boundary including midnight/time-zone handling; unknown release timestamp; bad geometry and swapped axes; SCL nearest-neighbor handling; never-imputed missing image; dimensional/scaling checks; duplicate source candidate reproducibility; holdout label shuffled or inaccessible without changing training config or outputs; fit-group exclusion for every OOF prediction; all corrupt variants of one sale inherit its split. Use artificial examples and preserve a few intentionally failing fixtures. No real price/coordinate pairs in tests.

**Nested cross-fitting lineage:** each prediction should carry hashes of feature fit, base fit, inner stack training folds, assigned validation fold, and outer exclusion. Example: for outer target D, hold D completely out, train base models on A/B to create out-of-fold gains for C, repeat so each source gets honest labels. If F uses a Ridge stack, fit its Ridge on another level of OOF predictions inside its base-train set. Reserve a geography or rotate nested calibration for choosing the margin and contender, not rows already used to fit the selector. Score D only after registry lock. If there aren’t enough source markets to support all inner levels, keep a non-stacked fusion baseline or use buffered spatial folds inside development cities and disclose the downgrade. Don’t pretend a leaky OOF estimate is transfer.

## C. Experiment matrix and compute priority

| ID | Tier | Essential comparison | What it can establish / cannot establish |
|---|---|---|---|
| E00 | CPU pilot | Audit counts and split overlap, dummy predictor, label permutation on development | Detect impossible results and pipeline bugs. No methodological claims. |
| E01 | CPU pilot | Median, coordinates, structural-only and full tabular under random and buffered splits | Quantify location and split optimism. Not evidence of optional imagery yet. |
| E02 | Pilot | Fixed blend, Ridge/concat versus anchor using spectral image features and one cached encoder | Establish opportunity and strong comparators on development geographies. |
| E03 | Development | Always-fuse vs cloud/age rule, quality-only, geography-only, disagreement-only and gain gate at matched coverage | Is the conditional gain signal distinct from quality or geography? Tune only here. |
| E04 | Development | Same-sale eligible captures, same-chip masking, matched near/far shuffles, modality missingness, time windows | Mechanism and shortcuts. Real scenes remain observational; synthetic masks are stress tests. |
| E05 | Confirmatory | Frozen contender vs anchor and one strongest frozen deployable fusion comparator on unseen metros; forward-time as separate readout | Supports or rejects the claim within the defined data scope. No tuning on final labels. |
| E06 | Transfer | CropNet weather anchor and fused baseline vs same recipe, held-out regions/time | Cross-task evidence. Different units and data provenance; no pooled absolute errors. |
| E07 | Optional only | Second encoder, robust training, quantile/calibration, resolution or sensor extension | Add only if E01–E06 expose a particular unanswered question and the compute budget allows. |

Use a small, equal-budget development grid with deterministic seeds as appropriate (for example, at most 12 settings per key comparator initially; log all attempts and failures). Confirmatory defaults: fixed frozen configuration, three seeds for stochastic models if budget supports it; deterministic tree baselines need not be rerun solely to claim seed counts. Separate preprocessing sensitivity from seed variation. Record expected outcome, config hash, wall time and memory per run. Provisional quote: cap pilot at 6 GPU-hours and 16 CPU-hours; cap the default confirmatory GPU queue at 24 hours and review after the first full fold. These caps are decision limits, not predictions. Extend only after profiling and approval.

## D. RTX 3050 runbook

### D.1 Verify the actual device before designing around it
RTX 3050 branding does not determine exact VRAM or laptop power limits. The workstation is not yet connected. After the plan is approved and the computer is attached, capture the actual device name, driver and available VRAM using `nvidia-smi`; verify local disk/RAM and the user-approved operating system (native Windows, WSL2, or native Linux as available). Choose one controlled environment using the [PyTorch installation selector](https://pytorch.org/get-started/locally/) and record locked package versions. Verify a small CUDA tensor operation, CPU/GPU output agreement on a synthetic chip, and measured autocast memory before processing actual data. Consult [NVIDIA’s 3050 family page](https://www.nvidia.com/en-in/geforce/graphics-cards/30-series/rtx-3050/) for context, not as a substitute for actual device inventory. No drivers, package installs or compute runs are authorized by the planning approval alone.

### D.2 Assign work where it belongs
Use CPU/I/O for download, data cleaning, geometry validation, windowed reprojection, Parquet filtering and statistical analysis. Use **the local RTX 3050** for eligible frozen vision embedding inference and small neural refinements after approval. Leave strong low-dimensional tabular baselines on CPU unless a locally benchmarked GPU variant is faster and prediction parity is acceptable. Don’t move raw data or GPU work to a paid cloud service without permission.

Start batch 4 and profile 4/8/16 if safe. Run inference mode with FP16 autocast only where validated; retain an FP32 spot-check path and store metrics/reductions at appropriate precision. Keep one GPU process at a time; monitor peak allocated and reserved memory, sustained temperature, throughput, failures and available disk. Use adaptive chunking, pinned host buffers only if beneficial, and reset/shrink on OOM rather than hiding missing outputs. Plan around a conservative GPU memory headroom of roughly 20% observed at steady state. Cache frozen embeddings with signatures based on checkpoint, selected layers, preprocessing, band order and chip geometry; do not extract them again for each fold. If using deterministic flags, record any performance cost or nondeterministic operators. Full-model fine-tuning isn’t a baseline requirement.

### D.3 Sizing and failure rules
A 64×64 chip × four uint16 bands is 32 KiB before masks, metadata and compression: 50k single-view chips are roughly 1.53 GiB raw; two-view capture for every sale roughly doubles it. Actual scratch growth depends on temporary rasters, retained scene windows, backup policy, embedding dimension and archive structure. A 768-dimensional float16 embedding for 50k chips is roughly 73 MiB before overhead. Establish a disk cap and checkpoint naming after inventory; prefer streaming windows and atomic, resumable shards. Verify enough headroom for both original and processed artifacts; don’t delete user files to gain space. Estimate duration as workload divided by *measured* throughput from the first 256–1,000 chips plus download/decoding overhead. If OOM persists at batch one or sustained runs are too slow, move to a smaller frozen backbone or spectral features first. Reduce development grid breadth before reducing held-out evidence.

## E. Reproducibility and release acceptance

Every run record includes Git commit, environment lock, source and download vintages, hashed dataset/split manifests, code and weights digests, preprocessing, config, evaluation seeds, time, device and memory, dropped examples with reasons, and warnings. Keep immutable metrics and reconstructed human-friendly reports distinct. Use a synthetic smoke test for CI; CI should not access real data, private credentials or heavy GPU runs. Validate one small reference run on a clean machine/checkout before sharing. Tag a reviewable plan before implementation, and an experiment freeze before opening final results. For releases, check package, model, dataset and output rights separately, and record exactly what future researchers can obtain independently.
