# Temporal evaluation procedure

Status on 30 December 2026 IST — forecasts locked, no county outcomes requested. The [preregistration](PIVOT_TEMPORAL_2026_PREREGISTRATION.md) governs all decisions.

[NASS methodology](https://data.nass.usda.gov/Education_and_Outreach/Reports%2C_Presentations_and_Conferences/Journal_Articles/Using%20Small%20Area%20Estimation%20to%20Produce%20Official%20Statistics.pdf) places the first county corn estimates in February of the following year. February 2027 is an estimate. No precise publication day was verified. A January state report, a [scheduled date](https://www.nass.usda.gov/Publications/Reports_by_Release_Day/), or a fresh timestamp alone is insufficient.

## Offline checks

Run from the checkout root. The audit is read-only. Never regenerate forecasts as part of scoring.

    export PYTHONPATH=src
    .venv/bin/python -m geoshift.modis_temporal_score audit

The reference SHA-256 is aa5e50a2d215474e3a1ff96fe5c55b1e6b517226f1520e11fc7f997b1db22b3f. The check covers registered files, forecasts, roster and donor map. It reads no new labels.

## After publication

1. Verify an actual USDA publication notice for the 2026 county corn grain yield estimates. Use release metadata without opening county values. Save the public evidence as notice.bin beside a private release.json containing url, published_utc (ISO 8601 with offset), crop_year (integer 2026), product ("county corn grain yield"), verified_published (true) and notice_sha256. The operator verifies content. The software checks the attestation, official host, timestamp and local evidence hash. If only a date is known, wait until that date is over in US Eastern time and document the conservative end-of-day timestamp.
2. Run the pin command at the first opportunity. It checks the current ProductOfAmerica mirror HEAD, the dated NASS crops bulk index, the previously audited annual county SURVEY TOTAL parser and the exact 120-key inventory. If stale, wait for the mirror. Stop for review on schema or parser drift. The selected snapshot is the first qualifying one captured here. The program does not search for a better edition.
3. Verify the private pre-outcome-lock.json in temporal-2026-v1/evaluation-v1. Retain its printed SHA-256 separately. The score command requires this digest and retrieves only the pinned target corn objects. The mirror stores multiple years together. Only the 2026 canonical grain yield is selected and persisted. Interrupted transfers can be retried against the same pin. Never replace a pin to recover support.

    .venv/bin/python -m geoshift.modis_temporal_score pin "$RELEASE_JSON"
    .venv/bin/python -m geoshift.modis_temporal_score score "$REVIEWED_PIN_SHA256"

## Interpretation

Stop without metrics below five observations in any target state, 30 observed matches overall or six states with three observed matches. Preserve missing and suppressed statuses. The shared scorer uses 2,000 paired within-state draws with seed 731. Negate the discovery scorer's gains and reverse interval endpoints so positive penalties mean higher aligned error. Replication requires both matched penalties at least 0.50 bu/acre and both lower limits above zero. Contradiction requires both at most −0.50 and both upper limits below zero. Otherwise the scored test is inconclusive. Report separately from discovery. No automatic release polling or scoring is enabled.
