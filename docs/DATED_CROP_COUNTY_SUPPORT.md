# Outcome-blind MODIS county support qualification

The preceding reference-window audit observed strong reliability in four
points, and weak reliability in a separate 8 × 8 source probe. Freeze this
larger geographic check before range reads. The only input selection uses
the saved 2022 Census county archive and public geography. No yield,
planted area, crop masks or weather values enter this audit.

- Draw four counties per state from Minnesota, Wisconsin, South Dakota
  and Missouri. Rank five-digit county GEOIDs by ascending SHA-256 of
  `geoshift-modis-county-support-v1:<GEOID>`. Keep all 16 selected
  counties, including unsupported cases. These are public source audit
  geographies, with roles in any eventual modeling panel still open.
- Use MOD13Q1.061 Terra tiles in 2022, with nominal observation intervals
  May 25–June 9 and June 26–July 11 and July 15 as the observation cutoff.
  Verify native sinusoidal grid, immutable object versions and both
  source dates. Use cell centers inside a 1 km projected interior buffer
  on Census cartographic boundaries. This defines buffered county
  vegetation support. Pixels have equal native area. Retain exact
  counts of intended, joint valid, individually rank zero and commonly
  rank zero cells and the span of observed retained dates. Use only
  finite calibrated NDVI in the product range −0.2 to 1.0, product
  pixel-reliability rank zero and in-window day-of-year.
- Require the union of the matched grid tiles to cover the entire
  buffered county and the same grids in both observation periods.
  The engineering support floor is 70% commonly good cells. Report
  pass counts by state, two-window date ranges, transfer reservations
  and incomplete or unverified states. This single-year sample
  decides whether to extend source qualification across years.
  It does not establish crop-specific coverage or predictive value.
- Cap the public STAC page at 2 MiB and imagery range reservations at
  64 MiB. Checkpoint county results only after both windows are verified.
  Preserve the primary roster and count an unfinished county as unresolved
  when an infrastructure or cost limit interrupts the audit.

Use annual NASS county corn-grain estimates when building the
separately locked label panel. Scope any weather anchor to fixed public
historical inputs available before its declared cutoff. Reprocessed source
todays and archive creation metadata alone cannot establish operational
historical availability.
[USDA annual county estimates](https://www.nass.usda.gov/Data_and_Statistics/County_Data_Files/Frequently_Asked_Questions/index.php)
