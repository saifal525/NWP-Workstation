# What has been exercised

## First forecast installer · 0.4.0 alpha 1

On 13 December 2026 the browser installer compiled WRF 4.7.1 and WPS 4.7.0 under a separate home directory on Ubuntu 24.04 x86-64 in WSL2. It extracted a cached, checksum-verified UCAR geography archive. The compiler and Ubuntu dependencies were already installed. We checked the package plan in simulation mode. We tested Windows distribution detection. A fresh Windows distribution import, installing missing system packages with elevated privileges and a native Ubuntu desktop remain unverified.

The small forecast button selected 00 UTC on 13 December for 48° N, 7.2° E. With two MPI ranks and validated cached GFS inputs, the new executables completed geogrid, ungrib, metgrid, real and wrf at 27 km. The viewer opened the seven hourly frames automatically. An overlapping request was rejected by the worker lock. Review and submission now check this lock too. After reopening the installer and confirming all three paths were recovered, we ran another six-hour forecast on four ranks. All five stages completed and the browser opened the second set of seven frames. These checks establish execution and file readability. Forecast skill was not evaluated.

## Browser and MCP release checks

On 13 December 2026, the browser launched two six-hour 27 → 9 km, four-rank experiments under Ubuntu 24.04 on WSL2. One reused cached GFS from 4 December 12 UTC. The other checked NOAA availability and downloaded f000 and f006 for 13 December 00 UTC within a 966 MiB cap. Both completed geogrid, ungrib, metgrid, real and wrf, with seven hourly files per domain. The first run automatically opened d01 and we selected d02 from Jobs. We used an isolated experiment root. No LLM was involved in these numerical runs.

A separate MCP client used one exact approval to launch the 27 km example with cached forcing. A repeated submission was rejected. Status polling reached completion. The client retrieved domain links, generated a Basic Plan PNG, inspected a point and requested a report. The [local model checks](local-models.md) tested drafting and planning separately from execution. These checks establish workflow operation for the tested cases. They do not measure forecast skill.

## Earlier solver checks

Ubuntu 24.04 under WSL2, 32 logical processors available, about 45 GiB of Linux memory. Cases used WPS 4.7.0 and WRF-ARW 4.7.1 with default static geography, GFS 0.25° f000 and f006, 2026-12-04 12 UTC, centered at 38.5°N 98°W. All cases used 40 vertical levels. Measurements include input checks and model stages and depend on machine and filesystem.

|Spacing in km|Staggered grid points per domain|MPI ranks|Hours|History files|Elapsed seconds|
|---|---|---|---|---|---|
|27|61 × 61|2|6|7|89|
|27 → 9|61 × 61|4|6|14|143|
|9 → 3 → 1|55 × 55|4|6|21|519|

Each run exercised geogrid, ungrib, metgrid, real and wrf. Checks included stage outputs, success markers, exact hourly filenames, NetCDF Times, dimensions, finite temperatures and nonnegative rainfall within rounding tolerance. Maps were rendered from every domain. The 1 km grid produced a final domain maximum of about 0.097 mm accumulated precipitation. This short, relatively dry integration cannot establish accuracy for convective extremes. No verification against independent observations is claimed.

Three-hour model comparison at 18 UTC on the two 27 km grids matched 3,600 cells. RMS difference was 0.0391 mm. A change in time step or processor layout can affect results. This is a workflow check rather than an attribution experiment.

Separate real geogrid checks for 27→9 km covered the equator near 179°E, southern midlatitudes, 70°N and 60°S. Mean center offsets for the central four cells were below 45 m. A different test at 73°S did not finish within the original 180 s budget during vegetation processing. Treat Antarctic and pole-spanning grids as unqualified. See [WPS projection guidance](https://www2.mmm.ucar.edu/wrf/users/wrf_users_guide/build/html/wps.html).

Relative humidity and dew point use vapor pressure from mixing ratio and the Bolton liquid-water saturation approximation. Example states were compared with MetPy. Surface pressure is distinct from mean sea-level pressure. Wind speed uses the magnitude of U10 and V10. Pressure, potential temperature and mass-level height in native profiles use P+PB, T+300 and adjacent staggered geopotential averages divided by 9.81. Warming layers are simple adjacent temperature increases. Sections sample nearest native columns at equal fractions of the latitude/longitude path. No spatial interpolation. Maps use a generalized geographic display and fixed scales. Plotting across a geographic pole is unqualified.

Run `python -m pytest` in the development profile. Optional `python tests/geography.py` runs real geogrid. Follow [the WRF tutorial](wrf.md) for costly model tests. The launcher cancellation test stopped a job in preparation, and duplicate authorization was rejected. Interruption of live MPI ranks remains unqualified.
