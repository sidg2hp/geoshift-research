# Development-only county yield acquisition

Freeze 24 full county identifiers from Minnesota, Missouri, South Dakota
and Wisconsin using the existing 48-county roster. Indiana, Kansas,
Kentucky and Michigan remain in outcome reserve. This source job requires
the completed pixel gate and never requests a reserve-state file. It
writes only a private staging file for the registered development analysis.

Use the commit-pinned ProductOfAmerica mirror at
`9aac7d9d76921af42d94a828d3460da9c0a12a07`. Its audited parser selects
annual county SURVEY entries in the TOTAL category and its canonical
corn yield is grain, all production practices and bushels per acre.
Its index pins the USDA bulk edition `qs.crops_20261017.txt.gz`.
Treat this as a retrospective edition of the USDA labels. The historic
release calendar dates when the published estimates were scheduled or
reported, and does not establish that today's mirror carries identical
then-published values.

Request only the 24 county-specific corn objects already verified by
HEAD, each with at most 128 KiB and independent hash receipts. Require
the full FIPS identity, state, commodity and unique canonical series.
Retain each numeric yield, suppression or missing value status for
2022–2024 as published by this source. No outcome-dependent substitution
or alternate county is allowed. Confirmatory outcome custody remains
separate.

[Mirror source at the immutable revision](https://github.com/ProductOfAmerica/usda-county-yields/tree/9aac7d9d76921af42d94a828d3460da9c0a12a07)
· [2022 crop release calendar](https://www.nass.usda.gov/Publications/Calendar/reports_by_date.php?month=02&view=l&year=2023)
· [2023 crop release calendar](https://www.nass.usda.gov/Publications/Calendar/reports_by_date.php?month=02&view=l&year=2024)
· [2024 crop release notice](https://data.nass.usda.gov/Newsroom/Notices/2025/03-19-2025.php)
