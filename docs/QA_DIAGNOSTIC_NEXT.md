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
