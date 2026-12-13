# Forecast desk · 2D products

Open **open.cmd** on Windows or run `sh open.sh` in the extracted folder on Linux. On the first visit, accept the science installation and open the viewer. On subsequent visits the launcher reuses that environment. Run setup again after changing releases. The generated practice file uses analytic fields, has no forecast skill and is stored under your home directory. No API key is required.

## Five minutes with the viewer

1. **Basic Plan** opens with a wind field and a three-hour rain total. On a real run it opens on the final saved frame. At initialization the missing earlier rain total is blank. Select **Accumulated precipitation** in the Product list to see the saved running total.
2. **Hover** over a coloured grid cell. Click or tap to pin it. Move the slider, play the timeline, drag a zoomed map or use Reset view. A pin follows the selected coordinates. **Save point** keeps up to 30 coordinate pairs in this browser for this local origin.
3. Choose **Four-Level Plan**. Compare 500 and 250 hPa above 850 and 700 hPa. Use a panel slider for a different hour. Click a panel header to enlarge it, then click again to restore all four. The main slider controls visible panels. The single-panel **Product** menu contains all pressure levels.
4. Switch to **0–1.5 km shear** and compare **0–6 km shear**. For example, strong flow at both heights can produce weak shear if the wind vectors are similar. Check the freezing level's vertical reference before comparing it with terrain.
5. Click a location, then open **Meteogram**, **Time-section** or **Tephigram**. Under **Chart settings**, choose a height range, parcel or hypothetical surface temperature and dew point. Clear both temperature boxes to return to the model profile. **Vertical diagnostics** also offers a Skew-T sounding, potential-temperature time–height plot and a cross-section to a second point.

![Synthetic demonstration with a grid probe](probe.png)

## Use your own data

Use trusted, fixed-grid WRF history files. From an activated environment, replace `RUN` with a directory of wrfout files or a single NetCDF file. Use an existing frame index. Index 6 means the seventh saved time, independent of the history interval.

```sh
nwp start RUN --domain 1 --open
nwp products RUN
nwp plot RUN shear.png --product shear015 --index 6
nwp probe RUN 44 -96 --product front850 --index 6
nwp chart RUN 44 -96 time-section column.png --index 6
```

Coordinates use degrees, positive north and east. Stop the viewer with Ctrl+C. Use `--domain 2` to open a nest from the same directory. Restart after changing the files. A run should have 1–300 ordered frames on the same grid and a consistent field inventory. The analysis guard limits maps to 600,000 horizontal cells and any single input variable to 12 million values per frame. Use smaller subsets on memory-constrained machines.

## Field definitions and limitations

|Menu or product ID|Interpretation|
|---|---|
|basic, fog|Earth-relative wind direction is from true north. Grid-aligned barbs are in knots. The sea-level pressure contour is a hydrostatic surface estimate with a 6.5 K/km lapse rate, less reliable in complex terrain. Fog Plan shades RH over water. Moisture alone cannot establish fog.|
|trail, low, middle, high, pw|Rain & Thunder shows the latest hour, orange and violet 0.1 mm contours for the preceding two hours, optional lightning, 70% cloud contours and column water. Cloud fraction maxima use ≥800, 450–800 and <450 hPa bands. Water vapour uses nonnegative QVAPOR times dry pressure thickness divided by gravity, including C1H/C2H on hybrid grids.|
|rain, temperature, humidity, dewpoint, wind, pressure, pbl|RAINC + RAINNC in mm, 2 m °C, RH %, dew point °C, 10 m speed m/s, surface pressure hPa and boundary layer m. Windowed rain needs exact endpoints. Resets are masked and active bucket counters are unsupported.|
|upper + pressure|1000, 925, 850, 700, 600, 500, 400, 300, 250 and 200 hPa. Adjacent log-pressure interpolation of mass-grid temperature, moisture, winds and geopotential height. RH shading, 60 m height contours and 5 °C temperature contours. Unbracketed levels are blank.|
|front850, front925|Signed horizontal [Petterssen frontogenesis](https://unidata.github.io/MetPy/latest/api/generated/metpy.calc.frontogenesis.html) on constant pressure using grid-relative winds and map factors. Positive values indicate strengthening potential-temperature gradients. Units are K per 100 km per 3 h.|
|shear01, shear015, shear06|Magnitude of the [bulk wind difference](https://unidata.github.io/MetPy/latest/api/generated/metpy.calc.bulk_shear.html) in kt. Destagger U/V, interpolate adjacent levels to 1, 1.5 or 6 km above ground, subtract the 10 m vector. No extrapolation. The common rotation preserves magnitude.|
|freezing, lowest|Highest warm-to-cold crossing in ft MSL and lowest crossing either way in m AGL. Interpolate mass-level temperature linearly in height. A zero plateau between opposite signs uses the first zero. An unresolved crossing stays blank. The probe reports both heights when terrain exists.|
|cape, cin, combined|Surface-based MetPy CAPE and CIN in J/kg. Maps sample a regular subset of columns, extending the nearest sample for display. The map states its stride. Check the exact local column with a tephigram. Combined adds 20, 35 and 50 dBZ contours.|
|reflectivity, tracks|Column maximum of REFL_10CM in dBZ where compatible. Otherwise an approximate constant-intercept rain, dry snow and graupel calculation. Neither is an observation. Experimental tracks associate ≥3 adjacent cells at ≥35 dBZ by nearest centroid over up to six outputs within 90 km per step. Interpret with the actual output interval.|
|maximum, gust, visibility, lightning, edr, waves|Maximum resolved 10 m speed over saved times is distinct from WSGSMAX. Other optional layers require matching fields on the same grid with recognized units, including AFWA_VIS or VIS in m, IC_FLASHRATE and CG_FLASHRATE in flashes/s, 3D EDR and wind-sea height HTSGW_WIND in m. EDR cannot establish the turbulence cause. No stand-alone wave download, CAT classifier or lightning inference.|
|Point charts|Meteogram wind barbs at 10 m and 850 hPa. Vertical time sections interpolate RH, temperature and winds without extrapolation, at 1, 3, 5 km or full height AGL/MSL. Tephigram axes rotate temperature and scaled log potential temperature. Parcel options use surface, mixed lowest 100 hPa or most unstable lowest 300 hPa. Hypothetical surface changes leave source data unchanged.|

The colour scales saturate at their limits. Hover reads the numerical grid behind the image, including values outside the colour range. Coordinates on the left and bottom refer to grid edges. Generalized outlines are for orientation. Check nearest-cell distance, especially near nest boundaries. Products depend on the installed profile and available variables. Optional native-only layers need validation on representative archives before operational use.

## Interfaces

All routes below are local GET requests. Use the zero-based index and product IDs from `/products`. For instance, `/plan.png?product=shear015&index=5` returns a PNG and an X-Grid header giving normalized left, top, width, height, column count and row count. `/probe?product=shear015&index=5&lat=38.5&lon=-98` returns coordinates, UTC, method and values. Grid x and y replace lat and lon for exact cell selection, with y increasing from the bottom. `/chart.png?kind=tephigram&lat=38.5&lon=-98&index=5` returns a profile chart. The legacy /map and /point routes retain their original field list.

For agent workflows, call list_weather_products on a completed managed experiment, use a supported ID with generate_weather_map or inspect_forecast_location, then call generate_point_chart. These tools run locally and share the calculation engine. No external AI service is contacted by the viewer.
