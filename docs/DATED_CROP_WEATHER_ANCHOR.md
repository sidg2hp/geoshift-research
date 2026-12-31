# County weather feature preflight

Bind the 48 counties in the dated MODIS roster to county-average daily
nClimGrid-Daily weather, using version 1.0.0 scaled EpiNOAA files.
This is a retrospective weather anchor. Its current scaled versions
can include revisions issued after the historical cutoff. An actual
as-issued forecast evaluation requires a separately validated weather
archive. Report that distinction alongside imagery dates.

Freeze twelve county Parquet objects for April through July in
2022–2024. Each county-year uses April 1 through July 24 inclusive.
Verify exact five-digit county FIPS, state code, one complete row per
day, temperature consistency in degrees C and precipitation in mm.
Verify URL, byte size, ETag and SHA-256 of each retrieved file.
Use at most 2 MiB per object and 24 MiB in aggregate. Save FIPS-level
missingness and stop if a planned day or join is unresolved.

For each of the four calendar groups, record mean minimum, mean
maximum and mean daily average temperature, maximum daily temperature,
total precipitation, dry days below 1 mm, days with maximum temperature
above 30 C, and growing degree days from the mean of minimum and maximum
temperatures individually clipped to the interval 10–30 C minus 10 C.
Isolate post-cutoff daily rows before computing any summary. No corn
outcome enters this acquisition or feature export.

[NOAA product and latency](https://www.ncei.noaa.gov/products/land-based-station/nclimgrid-daily)
· [EpiNOAA archive](https://arc.ncics.org/nclimgrid-overview/)
