# NWP Workstation

**A local numerical weather prediction workstation for WRF experiments, visualization and verification.**

By [Saif Obaid Saif AlDarmaki](https://github.com/saifal525) · 0.1.0a1 · research alpha

![Workstation showing a synthetic temperature field and point meteogram](docs/viewer.png)

Design nested Lambert grids, inspect the estimated cost, run an external WRF installation on Linux and explore the resulting NetCDF history. The viewer works offline with a synthetic example. No account, agent or language model is required.

## Five-minute viewer tour

Use Python 3.11 or newer. Python 3.12 was used for development. From this source directory on Linux or in WSL2, run

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[viewer]'
nwp doctor
nwp demo training.nc
nwp start training.nc
```

On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1` for the first two steps. Open [the local viewer](http://127.0.0.1:8931/). Select precipitation and scrub the timeline. The example simulates a moving rain cell with a cumulative rainfall field. Stop the server with Ctrl+C.

![Synthetic rainfall accumulation in millimetres](docs/rain.gif)

## What has been exercised

|Capability|Evidence and boundaries|
|---|---|
|WRF-ARW 4.7.1 and WPS 4.7.0|Six-hour 27 km and 27→9 km GFS integrations on Ubuntu 24.04 in WSL2. Two and four ranks respectively. Seven hourly files per domain.|
|Domain design|One to three grids, adjacent ratio 3. Plans for 9→3→1 km are experimental and blocked from execution.|
|Visualization|WRF-style T2 and RAINC + RAINNC, nearest-cell meteogram, PNG and GIF. Trusted local files only.|
|Verification|Paired interval rainfall scores and contingency counts. Users supply matched observations.|
|Interfaces|CLI, loopback FastAPI, browser and optional MCP stdio. CLI solver submission plus optional single-use operator approval for API and MCP.|
|AI|Optional Chat Completions proposal adapter. Fixture tested. No live provider or third-party agent certified.|
|Portability|Windows viewer and WSL2 model path exercised. Native Linux and macOS installations require separate validation.|

## Choose an installation

On Linux or WSL2 a clean checkout also supports the optional installer. Run `sh install viewer`, `sh install science`, `sh install wrf`, `sh install agent` or `sh install full` and activate the new environment with `. .venv/bin/activate`.

Install with `python -m pip install '.'` for standard-library planning and Linux WRF orchestration. Select `'.[viewer]'` for the graphical client, `'.[viewer,science]'` for Skew-T, `'.[agent]'` for MCP or `'.[viewer,science,agent,test]'` for development. No profile installs compilers, model binaries or geography. Allow roughly 12 GiB working space and 8 GiB available RAM for the small nested tutorial, in addition to software and static data. These are planning estimates. No GPU is required.

## Recipes and analysis

```sh
nwp plan examples/nests.json
nwp domain examples/nests.json > outlines.geojson
nwp compare examples/plains.json examples/physics.json
nwp plot training.nc temperature.png --index 3
nwp animate training.nc accumulation.gif --product rain
nwp point training.nc 38.5 -98
nwp sounding examples/profile.json sounding.png
nwp verify examples/rain.json
```

The included profile and observation pairs are synthetic. [WRF tutorial and scientific methods](docs/wrf.md) · [Six user paths and troubleshooting](docs/guides.md) · [Agents and privacy](docs/agents.md) · [Third-party software and data](THIRD_PARTY_NOTICES.md)

## Interfaces

```mermaid
flowchart TD
  Browser --> FastAPI
  FastAPI --> Core
  CLI --> Core
  MCP --> Core
  Proposal --> Core
  Core --> Domains
  Core --> Verification
  Core --> NetCDF
  CLI --> Jobs --> WPS --> REAL --> WRF --> NetCDF
```

While the viewer runs, use the [OpenAPI schema](http://127.0.0.1:8931/openapi.json) or try

```sh
curl http://127.0.0.1:8931/capabilities
curl -H 'Content-Type: application/json' -d @examples/nests.json http://127.0.0.1:8931/plan
curl -H 'Content-Type: application/json' -d @examples/rain.json http://127.0.0.1:8931/verify
```

`GET /map?index=2&product=rain` returns PNG. `GET /point?lat=38&lon=-98` returns the nearest series. `GET /jobs` and `GET /jobs/{key}` report progress. An explicit JSON POST to `/jobs/{key}/cancel` requests cancellation. Loopback assumes a trusted single-user machine. Never expose this service publicly.

## Limits and contributions

Only the demonstrated GFS configuration has real integration evidence. No ICON, ensemble, data assimilation, restart, satellite verification or operational forecasting support. Forecast correctness cannot be inferred from successful integration. See [contributing](CONTRIBUTING.md), [security](SECURITY.md), [citation](CITATION.cff) and [Apache 2.0](LICENSE).

