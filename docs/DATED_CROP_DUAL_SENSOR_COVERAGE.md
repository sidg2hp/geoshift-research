# Terra-first dual-sensor coverage check

Run only if the full Ohio 2023 Aqua check fails the source gate.
Keep the original Terra, earlier Terra and fixed Aqua results. Audit
all 18 original Ohio 2023 counties. Keep Terra day 145 as the early
image. In the late image, retain every rank-zero Terra day-177 pixel.
Fill only rejected Terra pixels with rank-zero Aqua day-169 pixels on
the identical native cell. This sensor priority is fixed for every row.
Never treat NDVI zero as missing. Validate archive dates and exact
versions separately and apply the same 70% common support floor.

Report single-sensor and composite paired counts on the same original
denominator. Record the number of Aqua fallback pixels and the range
budget used. Verify counts against the saved single-sensor audits
where those runs resolved. Reserve at most 96 MiB of new ranges, split
equally between sensor routes. Do not open yield outcomes. Qualifying
coverage allows a new prospective development comparison with phase and
platform provenance included as controls. It does not change any prior
source result.
