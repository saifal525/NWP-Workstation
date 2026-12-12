# External components

Apache 2.0 covers original project source. No model, geography, observations, weights, fonts or third-party binaries are bundled. Packages are obtained separately. See dependency metadata in docs/dependencies.json for the development environment. Verify distribution files and bundled native components before redistribution.

- [WRF](https://github.com/wrf-model/WRF/blob/master/LICENSE.txt) is an external model. UCAR requests inclusion of the upstream notice on copies. WRF is a registered UCAR trademark.
- [WPS](https://github.com/wrf-model/WPS) and [static data](https://www2.mmm.ucar.edu/wrf/users/download/get_sources_wps_geog.html) are separate. Verify each dataset's terms.
- [NOAA GFS via AWS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) provides forecast inputs. Record provider, cycle and access date. No provider endorsement. The example data generator is synthetic.
- Matplotlib, NumPy, Pillow, netCDF4, MetPy, FastAPI, Uvicorn, Pydantic and MCP retain their respective notices. Runtime dependencies are declared in pyproject.toml.

