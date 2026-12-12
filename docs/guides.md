# Working with the alpha

### Meteorologist

Follow the README viewer tour. Load a trusted WRF history file with `nwp start FILE`. Use the slider and export the map. Click to enlarge a plot. With native WRF pressure and thermodynamic fields, expand Vertical diagnostics to plot a transect or time-height section. For Skew-T install the science profile. The color scale is fixed across frames and clips visual extremes. Temperatures subtract 273.15 from kelvin. Rain adds RAINC and RAINNC in mm and does not difference intervals or repair bucket resets. Nearest point follows spherical distance, including when the requested location is outside the grid. Check the distance.

### Researcher

Follow [the solver tutorial](wrf.md). Compare plains.json with physics.json using the CLI. They differ in cumulus ID. Use identical forcing and geography. Compare valid times after spin-up. Only the baseline physics has integration evidence. For paired precipitation compare equal intervals and coverage. Bias is mean forecast minus observation, MAE averages absolute errors and RMSE is the square root of mean squared errors. At or above the threshold counts as an event. POD is hits divided by observed events, FAR is false alarms divided by forecast events, CSI is hits divided by hits plus misses plus false alarms. Undefined ratios are null.

### Student

Create training.nc. Plot frame zero and frame eight and explain the difference between an accumulation and a rate. Use the science extra for the synthetic Skew-T. Input rows are descending pressure in hPa, temperature and dew point in °C. The chart is thermodynamic context only.

### Local model developer

Use the [local model walkthrough](local-models.md) with a local server. Compare the returned recipe with your prompt and confirm units manually. Test malformed JSON and missing coordinates.

### Hermes user

Use the optional stdio example in [agent setup](agents.md). Ask for a domain outline, inspect the result and use the CLI for a reviewed run. The integration does not install a customized agent or enable automatic execution.

### Cloud AI user

Use a compatible MCP client with a deliberately chosen provider and a synthetic question. Model vendors may receive tool responses. Do not attach confidential data. A remote proposal requires explicit opt-in. No native Anthropic or Gemini API client has been qualified.

### Troubleshooting

Missing imports usually indicate a missing extra. Run doctor inside the actual solver environment. Check Vtable.GFS, GEOGRID.TBL.ARW and METGRID.TBL.ARW if WPS fails. Inspect the stage stdout and rsl.error.0000 for missing fields, MPI failures and CFL violations. A launch lock failure means another worker holds the same root. A crash can leave stale status. Confirm the operating-system process state before retrying. Preserve the failed experiment and use a new ID.
