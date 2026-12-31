# Next development-only acquisition diagnostic (not launched)

Prospectively sample at most 48 audited, new sales: up to four per
development commune × sale quarter (3 × 4). Freeze the candidate roster and
sample ranking by a domain-separated stable hash before any imagery request;
interleave strata round-robin, without replacement, and do not refill cropped
or censored strata. Exclude every previously attempted sale key and linked
stable parcel, including repeated transactions. Audit the candidate sources
and pin parcel, transaction, and per-stratum rules. If exact stable exclusion
cannot be verified, stop rather than claim a disjoint pilot. Keep the original
imagery rules and telemetry unchanged, with a separate ignored versioned batch.
Keep the original provider, time and cutoffs; max transfer envelopes 384 MiB
assets and 64 MiB catalog, max 3,600 seconds per single invocation. Explicitly
record planned, attempted, and right-censored counts per stratum, plus
aggregate scene-date clustering; do not treat repeated scene dates as
independent observations.

Use the private stage telemetry to decide which measurement to study next:
dominant red/SCL thresholds point first to masking or seasonal availability;
dominant full-band attrition warrants co-registration/valid-footprint checks;
censoring or source failures warrant acquisition feasibility review, not a
quality judgment. A mixed or sparse signal means no mechanism claim. On
previous acceptance rates this is failure-mode screening, not support for
cross-market performance, a selector or model training. No fetch until the
new cohort, disjointness, and stage-level instrumentation are validated.

## Private roster readiness

All 96 earlier attempted sales already contain exact, unique parcel identifiers
in the private audited table. The completed image export and manifest were
verified against that table. The pinned, already-cached DVF files yielded a
deterministic prospective roster of 48 distinct sale/parcel keys with no prior
key/parcel overlap, four in each of the 12 strata. No network lookup was needed
to recover old identifiers. The roster has no labels, addresses, or
coordinates; it is private and explicitly **not mutation-audited**.

The next step is a separate, bounded metadata-only whole-resource mutation
audit for the frozen new keys, with no replenishment on rejection. Pass the
exact sale/parcel/commune match and isolated-house audit before imagery. Pin
the new output schema/caps and place stage telemetry, planned/attempted/censored
counts and scene-date diagnostics in the separately versioned batch. Existing
instrumentation records private QA rejection stage and overlapping flags;
these are not yet connected to a new roster executor. No imagery was launched.

The metadata-only audit is separately bounded to 48 official whole-mutation
queries (five allowlisted identity/type fields, no price or address) and an
outer timeout of 900 seconds. The script records an unresolved attempt
atomically before each request, never substitutes a roster member, and pauses
the batch on transport/integrity failure. Do not continue automatically after
an interrupted or unresolved source query.

The gated executor requires exact roster/audit parity and every metadata
decision closed before contacting imagery. It uses one exclusive private
start marker, no replacement, the same scene/QA path, and no trainers.
Only per-stratum coverage and aggregate QA-stage/flag and scene-date cluster
sizes are reported. A killed or partial invocation is not automatically
resumed; derive censored counts from its existing atomic manifest.

## Completed diagnostic (25 December, 01:27–01:41 IST)

All 48 prospectively frozen sales passed the exact metadata audit. Every
commune-quarter stratum contributed its planned four attempts; none were
censored or unresolved. The completed export and chip manifest match the
audited roster and original fields, and no sale or parcel overlaps the
previous 96-sale imagery batch.

| Development commune | Attempted | Accepted | Fixed-QA rejection |
|---|---:|---:|---:|
| Bordeaux | 16 | 1 | 15 |
| Nantes | 16 | 3 | 13 |
| Toulouse | 16 | 4 | 12 |
| Total | 48 | 8 | 40 |

All 40 rejects failed the clear-pixel threshold at the early red/SCL screen;
11 also failed its spatial-validity threshold. Among the eight that passed
the early screen, none failed the full-band QA. The 48 selected scene instances
span 40 UTC acquisition dates, with a maximum of three instances per date.
Dates measure clustering only and are not independent observations. The
invocation reserved 101,190,219 asset-range bytes and 16,443,358 catalog
response bytes, within both caps. No image model or selector was fitted.
This diagnostic does not identify the proportion of failures caused by clouds,
shadows, other rejected classes, or missing data, and does not justify lowering
the original threshold or changing the chosen scene.

**Next bounded measurement, not launched:** first unit-test additive
clear-pixel loss accounting using synthetic SCL/validity fixtures: red invalid,
SCL no-data among red-valid pixels, and disallowed SCL classes among remaining
valid pixels, with cloud/shadow/other bins. Require the disjoint bins plus
clear pixels to sum to all 4,096 chip pixels without changing the QA decision.
If a separately approved, equally bounded audit later supplies a fresh
disjoint roster, record only aggregate counts; do not refetch these 48 or
interpret date clusters as independent. No further GPU work follows from
this bottleneck.

The offline loss-partition prototype is now fixture-tested only (no new
properties and no production telemetry hook). The fixtures cover every
existing 0–15 class value, red-invalid priority even over a flagged SCL
class, and nearest-neighbor 20 m→10 m alignment and nodata propagation on a
synthetic grid. The partition checks one and only one bucket per pixel and
uses the existing clear mask directly; it does not redefine classes or gates.
