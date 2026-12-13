# External components

Apache 2.0 covers original project source. No model, WPS geography, observations, weights, fonts or third-party binaries are bundled. Packages are obtained separately. See dependency metadata in docs/dependencies.json for the development environment. Verify distribution files and bundled native components before redistribution.

The desktop installer retrieves third-party archives directly from their providers. The WRF build rule adjustment applies only to the managed working copy. Upstream notices remain in the downloaded trees. WPS builds its included JasPer, zlib and libpng sources. Ubuntu packages and the optional [Canonical WSL image](https://releases.ubuntu.com/24.04/) retain their own licenses. Check upstream terms before redistributing third-party material.

- [WRF](https://github.com/wrf-model/WRF/blob/master/LICENSE.txt) is an external model. UCAR requests inclusion of the upstream notice on copies. WRF is a registered UCAR trademark.
- [WPS](https://github.com/wrf-model/WPS) and [static data](https://www2.mmm.ucar.edu/wrf/site/geog_data.html) are separate. Verify each dataset's terms.
- [NOAA GFS via AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) provides forecast inputs. Record provider, cycle and access date. No provider endorsement. The example data generator is synthetic.
- Generalized coastlines and national boundaries from [Natural Earth](https://www.naturalearthdata.com/about/), public domain. The [v5.1.2 source](https://github.com/nvkelso/natural-earth-vector/tree/v5.1.2/geojson) layers ne_110m_coastline and ne_110m_admin_0_boundary_lines_land are included as geometry only, rounded to 0.001 degrees. Use for orientation only.
- Matplotlib, NumPy, Pillow, netCDF4, MetPy, FastAPI, Uvicorn, Pydantic and MCP retain their respective notices. Runtime dependencies are declared in pyproject.toml.
