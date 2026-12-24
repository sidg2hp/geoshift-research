# Overnight development pilot — read before any scores

This run is engineering and exploratory only. Nantes (44109 / 44), Toulouse (31555 / 31), Bordeaux (33063 / 33) in 2024 are the only development labels authorized. No calibration or final metros are opened, no final lock is signed, no test/confirmatory claim is permitted. These rows cover exact communes, not whole metro areas or a representative French housing sample. Do not publish or redistribute row-level sources, exact coordinates, geometries, IDs, images linked to transactions, manifests, or model outputs.

## Pilot run gates fixed before scoring

1. Source/terms: official [geocoded DVF](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees) 2024 Tabular API resource e7421d40-c719-459c-a942-38d3a0a23fdf; three whole-commune, address-free exports (each hard-capped at 16 MiB). Archive exact response/checksums privately. Group before filtering home type. Per-candidate cross-commune completeness queries use no price fields; quarantine contradictions. Do not use comparable sales. Sale-time structural fields are retrospective snapshots, not verified real-time covariates.
2. Eligibility: zero known unresolved incorrect joins or split violations in retained rows; require ≥2 verified development communes with ≥16 audited unique audited sales and ≥4 occupied 2 km diagnostic spatial cells each for even an exploratory tabular holdout. Fold logic is geography-only, no within-commune random train/test. This cell floor is not an estimated effective independent sample size; no confidence or transfer claim is authorized. Full manual source audit under the data-acceptance sheet is a later gate, not implied by automated transaction-count checks.
3. Time/image: t0 = sale − 7 calendar days, strict additional full UTC day embargo before date-only t0, 180-day trailing capture window. Catalog-created and capture timestamps distinct; retrospective acquisition mode (publication not verified). One deterministic scene policy independent of prices. Retain no-image cases with reason. Before any comparative image score, require ≥2 eligible development communes with ≥12 imagery-success rows over ≥4 such cells each, zero date/parcel/support violations, accepted local QA, and report all exclusions. Otherwise report real imagery engineering smoke without comparative claims.
4. Methods and price: fixed log-price predictor target and train-only CatBoost constants (no test tuning); source median, geographic predictor, property structure + geographic Tabular T. With matched scene cohort add visual summaries and fixed GBDT concat F; clip neither target nor errors beyond eligibility bands already fixed. Evaluate T/F on identical image rows and all eligible rows with unavailable F routed to T. Absolute log MAE first; EUR MAE secondary via exp without correction. No inferential gate from this tiny pilot; risk controls and CropNet are later phases. UTC sale-month from t0 is a temporal feature, not learned final-market distribution.
5. Hardware: local Ubuntu NVIDIA driver and 6144 MiB GPU verified on host, default sandbox cannot access device nodes. Project-local dependencies only. Separate statuses for synthetic CUDA execution, real-image engineering, and exploratory matched-score computation. If a CUDA framework or access is not available, report CPU results and stop before arbitrary fallback claims.

## Records produced privately and reportable summaries

Record retrieval timestamp, exact endpoint/resource, response hashes and counts per approved commune, transaction exclusions, image asset URL/provider/scales/nodata and sensing/created timestamp, t0 status, availability reasons, capped payload, manifest checksum, git revision/environment and seed. Exposure to a market's outcomes during development disqualifies that market from confirmatory final. Report only safe aggregate metrics and limits, not record-level examples/photos. The stage owner records retention and stop reason before release or scale. No private IDs in logs.

| Stage | Status before execution | Allowed interpretation |
|---|---|---|
| CUDA synthetic plumbing | Not executed at gate definition | GPU runtime engineering only, never a study result |
| Sentinel real-image acquisition and model plumbing | Not executed at gate definition | Genuine real imagery but engineering smoke only |
| Matched T/F exploratory evaluation | Not executed at gate definition | Same rows and city-held-out development only if gates pass |
| Confirmatory sealed analysis | Not authorized by this pilot | No outcomes or score access |

### Reproducible engineering smoke entrypoints

- Project env: run uv sync with extra pilot and the tracked lock, preserving project-local state only.
- Intake: run the geoshift.acquire_dvf Python module from the project interpreter. It refuses to replace an existing snapshot.
- Tabular: run the geoshift.benchmark module. Imagery: geoshift.imagery with per-market cap 4 for initial smoke, then an approved expansion to at most 24. Benchmark with images explicitly when ready.
- Image engineering defaults frozen before collection: one nearest eligible real scene with deterministic tie-break; no quality-driven search after failures. 64 × 64 at native red 10 m on common grid; 20 m SCL nearest-neighbor after windowing. Spatial validity ≥93%, clear support ≥60%, cloud 8–10 and shadow 3 reported separately. Retrospective date filtering occurs locally using coarse municipal boxes and whole monthly public catalog queries. Local range-only COG access caps reserved bytes below 384 MiB per run. No use of this QA-filtered subset to claim natural quality robustness.
- Upstream dependency pin and private data artifacts are distinct; never copy local artifacts to Git even to make a smoke run reproducible.

Catalog engineering correction before any imagery scoring: an Earth Search item geographic bounding box can overlap the city while the asset's native projected grid cannot hold the whole chip. Use both red and SCL STAC grid shape/transform/CRS as pre-acquisition geometry guards, then check the actual COG footprint. Earlier smoke attempts are not silently treated as this revised protocol's accepted chips.
