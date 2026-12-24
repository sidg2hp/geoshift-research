# Review and decision log

## v0.1 — 24 December 2026

Status: review only. Nothing is accepted by silence. No model code, data download, GPU run, unblinding, external data request, or paper submission is authorized yet.

| ID | Decision to review | Recommendation | Revisit or stop if |
|---|---|---|---|
| D01 | Paper claim | Predict incremental gain relative to tabular, not causal price drivers | Prior work is equivalent or pilot cannot find an honest opportunity |
| D02 | Data route | DVF+ × Sentinel‑2; single houses, French metros with comparable provenance | Terms, timestamp availability, join error or coverage make it unsuitable |
| D03 | Timing | Distinguish capture from public availability; strict presale cutoffs; candidate 7 days with 30-day sensitivity | Forecast use case needs a different cut, or archive cannot verify availability |
| D04 | Split design | Buffered development, no-label held-out metro as primary, temporal as distinct secondary | Too few valid independent markets; report narrowed scope, not pseudo-replication |
| D05 | Main metric and thresholds | Metro-macro log MAE, paired city effects, predeclared practical gains and harm; secondary euro MAE | Real valuation cost changes the decision metric; revise before final results |
| D06 | Hardware and cost | Local RTX 3050 for eligible CUDA stages; CPU for GIS and cheap baselines; budget caps per phase | Workstation unavailable, low VRAM/disk, or benchmark misses time budget |
| D07 | Transfer | Fixed-cutoff CropNet corn before adding other tasks | Data/time/terms cannot meet the same standard; narrow claim |
| D08 | Publication | Pick target-year category after results and official call; private until owner approval | Benchmark contribution outweighs method, or evidence does not warrant main track |

## Review sequence

1. Approve or challenge D01–D04 together; data and split integrity matter more than model selection.
2. Confirm actual GPU/disk environment after the owner connects the workstation; approve realistic run caps.
3. Freeze baseline selection, metric and practical effect threshold using development information only.
4. Keep test labels behind a freeze gate; record every revision with date, rationale, previous value and affected artifacts.

## Revision entry template

Date / author / decision ID / prior choice / new choice / evidence / risks / downstream reruns / approval state.
