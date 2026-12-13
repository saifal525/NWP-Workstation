# NWP Workstation

**An open-source numerical weather prediction workstation for simulation, visualization, verification and AI-assisted atmospheric science.**

[Saif Obaid Saif AlDarmaki](https://github.com/saifal525) · Research alpha · [First run](docs/install.md) · [WRF tutorial](docs/wrf.md) · [Local models](docs/local-models.md) · [Validation](docs/validation.md)

[Download v0.4.0-alpha.1](https://github.com/saifal525/NWP-Workstation/releases/tag/v0.4.0-alpha.1) · [Watch the quick start](https://github.com/saifal525/NWP-Workstation/releases/download/v0.2.0-alpha.1/Quickstart.mp4) · [See a real WRF case](https://github.com/saifal525/NWP-Workstation/releases/download/v0.2.0-alpha.1/Overview.mp4)

**Run WRF from your browser, then explore maps, point values and vertical profiles.** Switch forecast products without rerunning the solver or writing a plotting script for every diagnostic. No AI account is required.

![Six-hour WRF example over the central United States showing wind, estimated sea-level pressure and three-hour precipitation](docs/forecast.png)

## Run a forecast without a terminal or an LLM

Start with the **[source ZIP](https://github.com/saifal525/NWP-Workstation/archive/refs/tags/v0.4.0-alpha.1.zip)**. Extract the whole folder. Setup can build WRF and WPS, install their prerequisites and retrieve global terrain and land-use data.

1. **Windows 11 x64** with WSL2 enabled · Double-click **Forecast.cmd**. **Ubuntu 24.04 x86-64** · In file properties allow **Forecast.sh** to run as a program, then choose **Run**. [Windows setup and prerequisites](docs/install.md)
2. Choose **Install and open** after reviewing the downloads. Allow 52 GiB free on Linux, or 60 GiB on Windows for a new Ubuntu environment. The build can take an hour or more. Leave the launcher running. Already have WRF, WPS and geography? Expand **Use installed models**.
3. Enter your latitude and longitude. Choose **Prepare a small forecast** to find a recent NOAA GFS cycle and preview a six-hour, 27 km grid. Review the map and download size. Choose **Start forecast**.
4. Follow downloads, WPS, real and WRF in **Jobs**. The viewer opens when the run completes. Click a cell and move the time slider.

For two grids, choose **Find latest GFS**, enter **27, 9** in the spacing field and choose **Validate and estimate → Review inputs & run → Start forecast**. Open each grid from **Jobs**. The prefilled historical date is for replay.

<details>
<summary>See the first-run wizard</summary>

![Ubuntu setup with no solver folders detected](docs/setup.png)

</details>

<details>
<summary>See the forecast review screen</summary>

![Reviewing the two-domain grid and validated cached inputs before launch](docs/forecast-review.png)

</details>

**Prefer local AI?** Expand **Draft with a local model**, enter a loopback port and model ID, and describe the run. Inspect the returned fields and follow the same review steps. We tested **Qwen 4 35B A3B** and **Qwen 3.8 27B** in LM Studio for recipe drafting and a structured planning call. WRF computes the forecast. [Test conditions and limitations](docs/local-models.md)

## Try the viewer without WRF

1. Download the [source ZIP](https://github.com/saifal525/NWP-Workstation/archive/refs/tags/v0.4.0-alpha.1.zip) and extract it.
2. **Windows 11** — Double-click `open.cmd`. **Linux or Ubuntu on WSL2** — Open a terminal in the extracted directory and run `sh open.sh`.
3. Confirm the science installation and open the practice viewer. Return with the same launcher next time.

You need Python 3.11+ and internet for installation. The installer checks prerequisites and may offer help installing missing software. Use `setup.cmd` or `sh install` to select another profile. The synthetic example works offline and requires no WRF compilation. For your own WRF simulations, use Linux or WSL2 and follow the [WRF guide](docs/wrf.md).

**Try it** · Hover over the rain band, click to pin a cell and move the timeline. Choose Four-Level Plan to compare winds aloft. Switch to 0–1.5 km shear, then open a time section. [Explore all fields, units and scientific limitations](docs/products.md).

|Forecast question|Where to look|
|---|---|
|Where is precipitation changing?|Basic Plan, Rain & Thunder, simulated reflectivity and candidate storm tracks|
|How does wind change with height?|Four-Level Plan and 0–1, 0–1.5 and 0–6 km bulk shear|
|Where are thermal gradients strengthening?|850 and 925 hPa frontogenesis|
|How moist or unstable is the column?|Fog and thermal fields, precipitable water, CAPE, CIN, freezing levels and tephigrams|
|How does one location evolve?|Meteogram, time section and pinned cell values|

## Developer installation

```sh
git clone https://github.com/saifal525/NWP-Workstation.git
cd NWP-Workstation
```

**Windows 11** · Open `setup.cmd` and choose **science**. For numerical simulations choose **wrf** to use Ubuntu via WSL2. Complete Ubuntu initialization first if prompted.

**Linux or Ubuntu in WSL2** · Run `./install` and choose a profile. For repeated use activate the environment with `. .nwp-linux/bin/activate`. On Windows use `.nwp-win\Scripts\Activate.ps1` in PowerShell.

The installer checks the computer, offers to install missing Python dependencies and can launch the offline demonstration. For automatic model setup use the Forecast launcher. The developer installer can connect existing builds. [Installation profiles, prerequisite checks and manual setup](docs/install.md).

```sh
nwp doctor
nwp start
```

Open [the local viewer](http://127.0.0.1:8931/). Move the slider, choose precipitation and pin a point. Stop with Ctrl+C. The demonstration is synthetic and works offline after installation.

![Synthetic example of cumulative rainfall over nine hours](docs/rain.gif)

## Two ways to operate the same model

|Manual operation|Optional model assistance|
|---|---|
|Enter the center and resolutions under Run forecast. Save the recipe or launch directly.|Ask a local model to propose a recipe. Inspect all settings on the same screen.|
|Use `nwp plan examples/triple.json` to estimate costs.|Use `nwp suggest` for a JSON proposal or `nwp local` for one tool call.|
|Use `nwp guide --recipe examples/plains.json` for a reviewed Linux workflow.|Use `nwp guide --ask` for the same steps starting with natural language.|
|Check `nwp list`, `nwp status ID` and `nwp report ID`.|Attach `nwp mcp` to a compatible client. An operator can authorize one exact recipe for execution.|

The [NWP Beast workflow tools](docs/agents.md) cover workspace checks, domain design, namelists, guarded execution, status, diagnosis, opening results and 2D products. Existing clients can continue using the CLI and MCP. The videos above show the earlier viewer workflow.

Read the [local model walkthrough](docs/local-models.md) and [MCP, Hermes and cloud guide](docs/agents.md). Model weights and credentials stay outside the distribution.

## Regional domains

Choose a center or fit the outer grid to a geographic box. Automatic projection selection covers low, middle and high latitudes. The current design uses one to three centered grids of equal point counts at 3:1 ratios. Review terrain coverage and grid placement before committing substantial resources.

![Domain planner with a 9, 3 and 1 km example around Japan. This is a planning illustration.](docs/domain.png)

```sh
nwp bounds examples/nests.json -105 34 -92 43
nwp domain examples/triple.json > outlines.geojson
nwp availability examples/plains.json
nwp compare examples/plains.json examples/physics.json
```

## Tested scope

|Area|Evidence and limits|
|---|---|
|WRF-ARW 4.7.1 and WPS 4.7.0|Real six-hour GFS integrations at 27 km, 27→9 km and 9→3→1 km with hourly histories. See [numerical results](docs/validation.md).|
|Inputs|GFS 0.25° GRIB2, user-supplied WRF NetCDF history and synthetic examples. No bundled forcing.|
|Surface products|Temperature, dew point, humidity, wind speed, surface pressure, boundary layer height and accumulated rainfall when variables exist.|
|Profiles|Tephigram, meteogram, Skew-T, nearest-cell time-height and vertical sections on compatible WRF files.|
|Verification|Paired rainfall scores and matched-window experiment differences. Users supply quality-controlled pairs.|
|Interfaces|CLI, FastAPI, browser, stdio MCP, local Chat Completions. No mandatory AI component.|
|Systems|Windows viewer and Ubuntu 24.04 under WSL2 tested. Other Linux distributions and macOS require separate validation.|

Allow roughly 12 GiB working space and 8 GiB available RAM for the nested tutorial in addition to the software and static geography. No GPU is required. Forecast skill has not been established. ICON, ensemble prediction, assimilation, restart, satellite verification and operational delivery are outside this alpha.

## Explore a forecast

```sh
nwp demo training.nc
nwp plot training.nc temperature.png --index 3
nwp animate training.nc accumulation.gif --product rain
nwp point training.nc 38.5 -98
nwp sounding examples/profile.json sounding.png
nwp verify examples/rain.json
```

The example sounding and verification pairs are synthetic. See the [six user guides](docs/guides.md) for analysis, sensitivity experiments and troubleshooting.

## Architecture and API

```mermaid
flowchart TD
 Browser --> FastAPI
 FastAPI --> Core
 CLI --> Core
 MCP --> Core
 LocalModel --> CLI
 LocalModel --> FastAPI
 Core --> GFS --> Jobs
 Core --> Verification
 Core --> Domains
 Core --> NetCDF
 Core --> Jobs --> WPS --> REAL --> WRF --> NetCDF
```

With the viewer running, inspect the [OpenAPI schema](http://127.0.0.1:8931/openapi.json) or run

```sh
curl http://127.0.0.1:8931/capabilities
curl -H 'Content-Type: application/json' -d @examples/nests.json http://127.0.0.1:8931/plan
curl -H 'Content-Type: application/json' -d @examples/rain.json http://127.0.0.1:8931/verify
```

`GET /map?index=2&product=rain` returns PNG. `GET /point?lat=38&lon=-98` returns a time series. `GET /jobs` and `GET /jobs/{key}` report progress. An explicit JSON POST to `/jobs/{key}/cancel` requests cancellation. Use only on trusted single-user hosts.

[Contribute](CONTRIBUTING.md) · [Security](SECURITY.md) · [Citation](CITATION.cff) · [Data and software notices](THIRD_PARTY_NOTICES.md) · [Apache 2.0](LICENSE)
