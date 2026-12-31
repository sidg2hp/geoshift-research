# Fresh development roster with established historic corn production

The first dated crop panel failed its joined support gate. Freeze a
larger county-disjoint draw before requesting any 2022–2024 outcomes
for the new counties. Keep Minnesota, Missouri, South Dakota and
Wisconsin as development states. Indiana, Kansas, Kentucky and
Michigan remain in outcome reserve. The earlier source audit and
label readout remain separate.

Define the frame by at least one million bushels of published annual
county corn production in at least two of 2017, 2018 and 2019. The
pinned CropNet USDA survey snapshots supply production and yield
columns, and the roster uses production only. This restriction targets
counties with established corn production and does not forecast yield.
It changes the eligible population relative to the unfiltered Census
county draw. Do not order counties by their earlier production beyond
the eligibility threshold or use the study-period outcome availability
to fill the roster.

Exclude all 16 original county audit keys and 48 timing-audit keys.
Draw 18 counties per development state by ascending SHA-256 of
`geoshift-modis-established-production-v2:<GEOID>`, requiring at
least 45 km between projected representative points within state.
Use the frozen 2022 Census county boundary vintage and the same
1 km interior buffer. Retain the unchanged July 25 decision cutoff,
sensor windows and 70% same-cell imagery floor for later qualification.
This registration freezes the roster only. Subsequent timing, pixel
and development prediction protocols must keep this fresh roster fixed.

Limit source reads to three pre-period CropNet USDA CSV objects capped
at 200,000 bytes each. Record the exact immutable revision, byte count,
row rules and hash before deriving the roster. The new study period
labels remain unopened.
