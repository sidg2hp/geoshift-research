# Confirmatory lock worksheet — v0.2

**Status: NOT LOCKED.** Blank items must be assigned, reviewed and frozen before any confirmatory labels or scores are opened. This is not authorization to execute. See [protocol](RESEARCH_PROTOCOL.md) and [data acceptance](DATA_ACCEPTANCE.md).

| Lock field | Required entry |
|---|---|
| Approval and access | Approver(s), operator, independent verifier, approved-not-before timestamp + timezone, ID of sealed storage and access boundary; no access before both time and approval. |
| Claim and baseline | Primary fixed-metro use case, T, single development-selected C, frozen P, development-only selection rule, fallback, cost claim scope. |
| Immutable data | Source and label vintages, exact t0 lead/boundary, feature-availability ledger, eligibility rules, manifests/digests for development, calibration and final metro roles, geometry and split digests, private input asset/model checkpoint/QA/preprocessing hashes. |
| Independence | Disjoint prespecified metro sets; list prior touched metros, per-metro admissible blocks after embargo, minimum effective blocks and minimum coverage precision, geography sample-size/power reasoning. |
| Execution | Git/config/environment digests, base/gate/calibration fit manifests and lineage, seed schedule, expected result schema, compute and failure caps, sealed outcome table hash from custodian. |
| Score formula | Macro paired log-price MAE over the same eligible sales and equally weighted fixed metros; reporting absolute gain and defined relative denominator; zero-denominator convention and EUR point transformation. |
| Pass definition | Gain vs C lower bound >0 and point estimate ≥ practical threshold (candidate 1%); one-sided upper bound of worsening vs T < approved noninferiority margin (candidate 0.5%); predeclare exact worst-city guardrail and minimum effective blocks. |
| Inference | Paired block geometry, resampling procedure/count/seed, confidence levels, joint pass logic and secondary multiplicity rule; metro-population inference prohibited without separate evidence. |
| Secondary and falsification | Fixed post-acquisition main; pre-acquisition timing/cost separately if run, matched coverage by seeded label-free outcomes-blind ranks/random comparator, separate temporal/within-city studies, paired masking with fixed/visible metadata and CropNet scope. |

## Single unblinding and scoring sequence

1. Custodian dates the sealed lock and stores read-only hashes and role assignments. Fail closed if required fields are blank, any metro has been used in discovery/tuning, approved-not-before time is not met, or provenance and minimum-block checks fail. Labels remain unavailable to scoring and modeling users during fit and prediction export.
2. Run synthetic/data-contract integration test, verify frozen checkpoint/config/features/costs and prediction hashes with no label joins. Export predictions, fallback routes and fixed comparator versions independently to each final metro; retain all eligible rows and stable identifiers; no final outcomes or target-dependent recalibration.
3. Authorized scorer verifies the date/approval gate and digests, joins once to the separately sealed outcome table, and writes an immutable scoring/audit record including access timestamp and registered primary/secondary results.
4. Save claim/disposition as superiority plus noninferiority plus guardrail, failure, or inconclusive (if precision/integrity cannot support the claim). Never revise the present test thresholds, features, metro assignments, comparators or model configuration in response to outcomes.

## Changes and integrity exceptions

Predeclare replay candidates: corrupted/unreadable file with authenticated matching hash recovered, incorrect join-key wiring detected from a deterministic data-contract test, missing planned batch while identical inputs/config can be recovered, or an equivalent verified infrastructure fault. Stop and log timestamp/version/digests before repair; preserve original outputs as invalid/incomplete, have an independent reviewer approve the smallest allowed correction, replay once if criteria match, and disclose original and revised provenance. No replay for metric disappointments, ambiguity about a guess, feature redefinition or hyperparameter/model choice. Any substantive change after unblinding is exploratory on this test or requires a new untouched sealed cohort. Unresolved integrity fault means no confirmatory result.

Lock identifier: **TBD**. Approved-not-before: **TBD**. Reviewer approvals: **TBD**. Outcome access: **not opened**.
