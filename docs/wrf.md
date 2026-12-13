# Six hours over the central Great Plains

This tutorial uses an external distributed-memory WRF-ARW 4.7.1 build and WPS 4.7.0, default static geography and GFS 0.25° pressure-level GRIB2. Consult the [WRF build guide](https://www2.mmm.ucar.edu/wrf/users/wrf_users_guide/build/html/compiling.html), [WPS documentation](https://www2.mmm.ucar.edu/wrf/users/wrf_users_guide/build/html/wps.html) and [WRF namelist reference](https://www2.mmm.ucar.edu/wrf/users/wrf_users_guide/build/html/namelist_variables.html). The desktop launcher can retrieve these separately under their own terms. Use the MPI launcher matching your compiler and model build. Run on a Linux filesystem. Windows drives cannot represent normal WRF history names with colons.

## Browser walkthrough

Follow [forecast setup](install.md). Enter 38.5, -98, spacing 27, 9 km, 61 by 61 points, 40 levels, four ranks and six hours. Pick a currently available GFS cycle. Use the example date only with matching cached files. Validate, inspect the map and namelists, then review inputs. The cap for a partially cached cycle conservatively covers all files. Start once. If a file fails cycle, lead or GRIB checks, inspect the cache before retrying. A valid header alone cannot establish that every required field is present.

Track the stage in Jobs. Confirm seven hourly frames on each grid, then compare rain at the same valid time. Different cycles will produce different results. If a run fails, use Diagnose and inspect the experiment logs. Experiment IDs, recipe and input manifests are local. The app supports one running solver per experiment root. The GFS workflow requires outer spacing of at least 9 km.

## Command-line preparation

Set WRF_ROOT to the directory containing main/wrf.exe and run/, WPS_ROOT to the directory containing geogrid.exe and its tables, WPS_GEOG to your static data directory. Export these shell variables before starting. Run from a clean workspace in the activated environment.

```sh
nwp doctor
nwp plan examples/plains.json
nwp prepare examples/plains.json review
```

Inspect review/namelist.wps and review/namelist.input. The command refuses an existing directory. The managed runner renders its own namelists from the JSON recipe in a fresh directory. Changes to review copies are preserved but never consumed. Change the recipe for managed runs.

## Forcing

The examples specify 4 December 2026 12 UTC. If that cycle is unavailable select another complete UTC cycle in both JSON files. Get f000 and f006 from the same cycle. Allow around 1.1 GiB total. The optional downloader uses NOAA's public S3 distribution. Network retrieval has fixture tests only. It requests complete files, applies a total transfer cap, retries I/O failures twice and reuses checked files.

```sh
nwp fetch examples/plains.json --cache forcing --budget-mib 1500
```

Alternatively place the two GFS files named by the plan in a dedicated directory. Use the actual directory printed by fetch as the input. Archive retention is provider dependent. The reader checks the GRIB envelope, reference time and one instantaneous forecast lead. A complete meteorological inventory is still required. This pilot expects 34 metgrid levels, four soil levels and 21 land categories. Check the metgrid files before relying on another product.

## Launch and inspect

```sh
export NWP_EXPERIMENTS="$HOME/nwp-experiments"
nwp run examples/plains.json --inputs forcing/20261204T12Z
nwp list
```

Substitute the returned ID in `nwp status ID`. To interrupt use `nwp cancel ID`. Once complete, use `nwp start "$NWP_EXPERIMENTS/ID"` with the real ID. This selects d01. For the inner timeline use the same directory with --domain 2 or --domain 3. After the first job finishes, use `nwp run examples/nests.json --inputs forcing/20261204T12Z` for 27→9 km. Do not run overlapping solvers. A per-root advisory lock guards CLI workers.

Each directory includes experiment settings, binary and input SHA-256 records, namelists, stage stdout, status, timestamps, NetCDF and intermediates. Preserve recipe.json, experiment.json, software_versions.json, input_manifest.json and both namelists for replay. Match external static geography and compiler settings separately. Regenerate using a copied recipe. No bitwise reproducibility guarantee. No automatic deletion.

### Three-resolution case

Run `nwp plan examples/triple.json` before `nwp run examples/triple.json --inputs forcing/20261204T12Z`. This case uses 55×55 staggered points on 9, 3 and 1 km grids. It is a smoke test with a small inner region. Check parent spin-up, terrain, resolution transitions and convection assumptions for scientific work. See [validation](validation.md). Select a center and dimensions or use `nwp bounds examples/nests.json -105 34 -92 43` to fit the outer grid to west, south, east and north. Save the recipe object, not the entire planning report. At most 401 points per axis and 8000 km per side are allowed. Validity also depends on projection. Do not use for global or pole-spanning simulations.

## Numerical interpretation

Grid dimensions are staggered point counts. Each centered child spans (n−1)/3 parent intervals with equal side margins. The preview uses a spherical earth and approximate geographic outlines. Auto selects Mercator below 20° absolute latitude, polar stereographic from 60° and tangent Lambert in between. Check actual geo_em coordinates, surface categories and terrain. Plans allow three domains. The execution pilot accepts up to three grids with outer spacing ≥9 km. The operator must verify forcing is appropriate for the chosen grid. The step is at most four seconds per kilometre, chosen to divide 900 s with integer 3:1 subcycles. Check CFL and reduce the step through a separately reviewed configuration if terrain or strong flow demands it.

The teaching configuration uses WSM6, YSU, Noah, RRTMG and Kain–Fritsch on grids coarser than 4 km. The recipe exposes mp_physics IDs 6 or 8 through microphysics and cumulus IDs 1 or 3 through cu. Finer grids disable the cumulus scheme. These are study choices. No claim of suitability for a particular case. Feedback defaults off. A short integration includes spin-up. Never interpret the tutorial as validated forecast skill.

Resource estimates scale with grid cells, levels, fields and frame count. Default policy caps are 4 ranks, 12 h forecast, 1800 s wall time, 8192 MiB estimated memory, 20000 MiB estimated workspace and 2200 MiB downloads. See .env.example. These are preflight checks and a free-space guard, not OS quotas. Runtime is unspecified. Use external resource isolation for hard limits.

## Validation

For an optional integration test install viewer dependencies, export the paths and run `python tests/real.py examples/nests.json forcing/20261204T12Z` after package installation. This starts a real solver. It checks stage completion, counts, timestamps, cell shapes, finite fields and renders both domains. The reference tests used 61×61×40 grids, 6 h duration and hourly files. Actual field values vary by model build.
