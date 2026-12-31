# Independent geography study, 29 December 2026

**Stopped at historical source qualification.** There is no independent score or directional finding. All 22 candidate states remain unscored. The [registered design](PIVOT_INDEPENDENT_GEOGRAPHY_PREREGISTRATION.md) requires three distinct observed 2017–2020 annual corn grain yields in bushels per acre per matched county, using the same history source for source and target. It requires stopping if documented raw observations cannot be separated from other values.

## Evidence reviewed

The [Cornell eCommons release](https://hdl.handle.net/1813/117262) by Fan et al. was issued 7 July 2025. The later object-storage timestamps describe the downloaded copies. After initial HTTP 429 responses, the three registered publication files were recovered. The full archive was hashed as opaque bytes. Only the NPY header was parsed. No county rows or yield values were decoded.

| File | Bytes | SHA-256 |
|---|---:|---|
| combined_dataset_weekly.npz | 1,113,038,922 | f2d38c635ea88dcc972ac2cb857dcbdc81f488611be25b951d34f9c940a12882 |
| README_USCrop.md | 7,745 | ff5ce731f783bf036e0d97d7b9683c6c0134e3cf738294030a34654276ec2c4e |
| column_names.csv | 9,279 | 7ba01c1b50d44325f1510584d8205d683c7161e782cc743db93bcc3249b83feb |

The archive matched the response length and multipart ETag e1939205bf376cc48eaf21ac8324c7d8-133. Both documentation files matched their ETags. The sole member data.npy has shape 124,320 by 6,322, column-major little-endian float64. The 153 dictionary ranges cover all 6,322 columns. These checks establish file identity for this review.

- The [column dictionary](https://ecommons.cornell.edu/bitstreams/48ea206d-0f39-4eba-918a-dd25da5a17b5/download) and [linked sheet](https://docs.google.com/spreadsheets/d/1hhQ8lGzfgLLyl-gKX13NNboJFywIsJoJOKdttx9hKxE/edit?usp=sharing) label zero-based column 2 as corn_yield from USDA. They do not identify the grain series, units or an observation-status field.
- The [release README](https://ecommons.cornell.edu/bitstreams/fc3f219b-6f91-4e89-80e6-2b2819ad7115/download) describes incomplete coverage. Its missing-code entry is an unfilled template. It gives no guarantee that every finite corn value is a raw observation. This does not demonstrate that any imputation occurred.
- [Fan et al., Dataset Details](https://arxiv.org/pdf/2111.08900) describe excluding unavailable labels from loss. The authors' [conversion script](https://github.com/gomes-lab/GNN-RNN/blob/2daa02cde350d61f990d422a6401bc6fd51c5e29/cnn-rnn/convert_to_npz.py) serializes an already assembled CSV. Neither documents upstream treatment of suppression or filling for this release. NaN handling in model code cannot certify finite entries. A later edition cannot replace the registered archive.

## Decision and replay

The original lock and all eight input hashes verified. No history medians were formed, so the roster, support, pixel QA, matching, prediction and post-join gates are unevaluated. No candidate imagery, weather or 2025 outcomes were requested. No reserve county was extracted or scored. The previous ten-state comparison stands alone.

Run `PYTHONPATH=src .venv/bin/python -m geoshift.modis_independent_qualification` to replay the checks on the pinned files and the recorded documentary decision. The private receipt is in the independent-geography-v1 run directory as qualification-lock.json, SHA-256 58a6e9c4b1f9958d1dfb10cf9e0ade24e3b59ee0e6fd462627892cf5d0875845. The code verifies the reviewed documents by digest. It cannot infer raw status statistically.

A further study would need release-specific evidence identifying the grain series, units and the handling of missing, suppressed and imputed values, or a separately registered source change before target inspection. Preserve this stop in either case.
