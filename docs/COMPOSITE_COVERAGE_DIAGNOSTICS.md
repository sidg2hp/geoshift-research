# What the composite coverage receipts explain

## Original invocation

The original 27 resolved pairs all had three distinct eligible sensing days.
One passed both arms, four passed only the newest single scene, and 22 failed
both. Every observed loss was a fixed QA rejection. There were no observed
scene-count, grid, or radiometry rejections. In the four discordant rows there
was a qualifying newest scene, but the composite failed at least one of its
two support thresholds. Its 93% spatial and 60% clear requirements apply
after demanding two observations per pixel. A scene's clear pixels can
therefore contribute to the single-scene pass without contributing to a
composite pass unless another scene supports the same pixels.

The original receipts do not contain the local masks or separate rejection
margins. They cannot distinguish insufficient spatial support from
insufficient clear overlap or apportion failures across clouds, shadows and
nodata. In the four discordant rows, four of eight older selected tiles had
catalog cloud cover above 60%. The one both-pass pair included a newest tile
with 68.05% catalog cloud cover. These are tile-level descriptions. The QA
threshold uses parcel-centered chip pixels.

Range reservations account for 402,214,132 of the 424,986,878 combined
range and metadata bytes budgeted (94.64%). The 39 catalog pages account for
18,420,581 response bytes and the saved product XML files for 4,352,086 bytes.
The original run started 83 scene reads for 28 dispatched sales. Fifty-five
reads were for the second or third sensing day. The 83 requested scene
instances represented 79 distinct items. The average range reservation was
4.85 MB per started scene. The object receipt lists 393 COG versions,
including 315 optical objects and 78 SCL objects. It records object identities
but has no byte counter by band or request. The original full-band path
requested optical windows even for scenes that later failed chip QA.

## Completed 48-sale cohort

The separate continuation received a termination signal after 262.92 seconds
and resolved two of the 21 censored pairs. A registered recovery resolved the
remaining 19 under the unused continuation budget. The original 27 completed
pairs and known single-scene rejection were carried forward from their
receipts. Completed pairs were never reread. All 48 pairs are now resolved.

| Commune | Both pass | Single only | Composite only | Neither passes | Total |
|---|---:|---:|---:|---:|---:|
| Bordeaux | 0 | 2 | 0 | 14 | 16 |
| Nantes | 0 | 0 | 0 | 16 | 16 |
| Toulouse | 1 | 2 | 2 | 11 | 16 |
| **Total** | **1** | **4** | **2** | **41** | **48** |

The single-scene arm passed 5/48 (10.42%) and the composite passed 3/48
(6.25%). The paired difference was −4.17 percentage points. The two
composite-only successes both occurred in Toulouse. The 21 completed
follow-up pairs contributed two composite-only successes and 19 joint
failures. These are descriptive counts for this development cohort.

The continuation recorded chip support separately. All 19 composite
rejections in the newly completed pairs failed the two-observation clear
threshold. Fourteen failed clear support alone and five also failed the
spatial threshold. The median composite clear support among those
rejections was 0%. The original four single-only successes have no saved
local QA margins, so their individual failure mechanisms remain unresolved.

The two continuation invocations reserved 309,961,954 additional range
bytes (295.60 MiB). They started 66 scene reads and completed 65, including
reconstruction of the partially read pairs. Optical COGs accounted for
99.05% of those reserved bytes. Green, blue and NIR together accounted for
74.11%, the three bands the proposed red/SCL screen may defer. This is a
measured byte allocation. It does not measure the savings of screening.
The full experiment reserved 712,176,086 range bytes across all invocations.
The merged decisions, archived scene selection and cumulative budgets were
reconciled offline.

See the [continuation registration](COMPOSITE_COVERAGE_CONTINUATION.md) and
the [fresh-cohort early-screen proposal](COMPOSITE_COVERAGE_EARLY_SCREEN_PROPOSAL.md).
