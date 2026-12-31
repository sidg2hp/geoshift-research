# Fixed Aqua late-window source check for Ohio 2023

The six-state Terra panel failed its county coverage gate in Ohio 2023.
The immediately preceding Terra composite recovered only 3 of 11 cases,
so even retaining every initial pass would leave 10 of 18. Preserve
both source results. Evaluate one Aqua late window on all 18 Ohio 2023
counties, including the seven original passes.

Keep the Terra early window on day 145. Use Aqua MYD13Q1.061 day 169
for the second window. These 16-day nominal windows do not overlap.
Require the identical native grid and rank-zero QA rules, July 25 archive
cutoff, 1 km buffer, and 70% common support. Check Aqua independently
against its own observation-day, asset size and ETag receipts. Preserve
all 18 denominators and cap range reservations at 96 MiB. Report source
availability and the 12-county floor. Freeze the other 306 row receipts.
No outcomes enter this source check.

The Aqua observations differ in timing and platform. Any subsequent
predictive analysis requires a separate registration with identical
Aqua windows for every donor and receiver in this state-year. Report a
source-informed retrospective development result only.

[Official Aqua product description](https://data.nasa.gov/dataset/modis-aqua-vegetation-indices-16-day-l3-global-250m-sin-grid-v061-d048e)
