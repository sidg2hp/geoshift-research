# Source-stability routing on fresh states

The new rule uses local, paired expert errors from multiple source
states. It defaults to fusion when eligible imagery is available and
requires a positive worst leave-one-state-out harm margin before it
switches to the weather expert. Source experts and the Mao adaptation
follow the existing model specifications. The router and all expert
predictions were frozen before fresh outcomes were requested.
[Registered design](FRESH_GEOGRAPHY_ROUTER_PROTOCOL.md)

## Source and policy behavior

The weather and archive-time audits resolved all 66 planned counties.
Each of 175 source training rows preceded the 2024 model cutoff and
cleared a 40 km embargo against every new test polygon. Policy fitting
used 158 eligible source rows with out-of-state paired expert errors.
Only the four fresh state codes were allowlisted in the outcome reader.

| Fresh state | Planned counties | Image eligible |
| --- | ---: | ---: |
| Arkansas | 15 | 15 |
| North Dakota | 18 | 0 |
| Pennsylvania | 18 | 15 |
| Tennessee | 15 | 11 |

North Dakota made the original six-pair-per-state source gate fail.
The original command exited before requesting any test yields. The
separate sparse-imagery analysis retained all four states and every
planned county, preserved the original pixel QA and evaluated the common
weather fallback.
[Outcome-blind support adaptation](FRESH_GEOGRAPHY_SPARSE_IMAGERY.md)

The frozen source-stability predictions were exactly equal to always
fusing on all 66 counties. Of 41 image-eligible counties, 33 had the
required four nearby source states. All their worst leave-one-state-out
harm margins were negative, ranging from −6.35 to −0.73 bushels per
acre. The other eight image-eligible counties used the model's
insufficient-local-support default. Thus neither dropping the positive
margin requirement to zero nor loosening it to a smaller positive value
would have produced a weather switch among those 33. The analysis does
not test relaxing the source-domain support condition.

## Held-out comparison

The sparse-imagery test scored 60 observed outcomes, 37 with eligible
imagery. North Dakota contributed 18 outcomes under the common weather
fallback. The other three states contributed at least six paired rows
each, meeting the separately registered support rules.

| Held state | Observed / eligible | Weather MAE | Always fuse MAE | Mao MAE | Source-stability MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Arkansas | 14 / 14 | 25.70 | 20.07 | 20.07 | 20.07 |
| North Dakota | 18 / 0 | 18.98 | 18.98 | 18.98 | 18.98 |
| Pennsylvania | 17 / 14 | 42.15 | 32.97 | 33.19 | 32.97 |
| Tennessee | 11 / 9 | 34.67 | 28.15 | 28.15 | 28.15 |
| Equal-state macro | 60 / 37 | 30.37 | 25.04 | 25.10 | 25.04 |

The unit is bushels per acre. Mao chose weather for one eligible
Pennsylvania outcome. The new router's macro improvement over Mao was
0.056, with a conditional paired interval of [0.000, 0.168]. Its
improvement over always fusing was exactly zero. There were no joint
state wins. The development gate failed.

The per-row oracle, which chooses the lower realized error from the
same two forecasts, scored 24.568 macro MAE. Its 0.475 gain over always
fusing is an exact retrospective upper bound on the gain of any hard
selector between these two fixed experts on these observed rows. It
falls short of the registered 0.5 improvement threshold. This means
that changing only the router cannot produce a qualifying gain on this
scored cohort, regardless of how the policies are tuned.

Offline replay reproduced the prediction file, model registration,
outcome table and scores byte for byte. All 66 cached outcome blobs
matched their recorded digests. Their state codes are restricted to
Arkansas, North Dakota, Pennsylvania and Tennessee.

## Submission relevance

A held-state test of this conservative switch directly tests whether the
proposed rule acts on evidence that fusion hurts. Its no-switch result
is a failure to deliver a strict gain over always fusing, independent
of the labels or the scoring denominator. The local rule has no
formal guarantee for unknown domains. A new main-track claim about
mixture robustness would also need to distinguish itself against work
that already addresses robust routing over populations of source
domains. [Dann et al., NeurIPS 2025](https://papers.neurips.cc/paper_files/paper/2025/hash/39c60dda48ebf0a2e5dda52ce08eb5c8-Abstract-Conference.html)
