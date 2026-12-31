# Earlier-Terra acquisition check for rows with insufficient common support

Run this outcome-blind source check only if the frozen 108-county
Terra panel fails its registered coverage gate. Keep that panel's result.
Restrict reads to its resolved below-floor rows in the state-years that
missed the 12-county floor. Unresolved transport failures receive no
substitute image in this check. Preserve every row denominator.

Identify the weaker of the two fixed windows using its full-county
rank-zero area fraction, using the late window on ties. Replace only
that window with the immediately preceding 16-day Terra composite.
The original early and late starts are day 145 and day 177. Replacement
starts are day 129 and day 161. This keeps the two selected windows
disjoint and retains the same sensor, product version, 1 km buffer,
native grid, observation-day checks, last-modified cutoff, rank-zero
mask and common 70% support threshold. Verify timing against July 25
and use exact archived asset versions. Reject ambiguous or incomplete
replacements.

Reserve no more than 96 MiB of uncached HTTP ranges per year and only
read the registered windows. Report initial and recovered coverage,
shifted-window assignments, byte reservations and all failure reasons.
A recovered case is acquisition evidence only. Any predictive comparison
with shifted windows needs a separate registration and must account for
the change in acquisition timing in the quality-only and shuffle controls.
