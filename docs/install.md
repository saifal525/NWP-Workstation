# Installation and diagnostics

## Browser forecast launcher

Use a new extracted folder per release. Prerequisites are Python 3.11+ with venv, an initialized Linux user, a browser, and an external MPI build of [WRF and WPS with static geography](wrf.md). For Windows, use Ubuntu 24.04 as the default WSL2 distribution. If Ubuntu is missing, the existing setup.cmd workflow offers WSL installation under the wrf option. Administrative setup, Linux user creation, compilation and geography acquisition may require work outside the application.

Double-click **Forecast.cmd** on Windows. For Linux, enable executable permission in file properties and run **Forecast.sh** from the file manager. The equivalent shell command is `sh Forecast.sh`. The launcher starts a one-use setup page on loopback. Enter absolute Linux paths to trusted installations. The three fields show the expected files. Check **Remember** to store paths in `~/.config/nwp-workstation/forecast.json`. On Windows-mounted folders the launcher keeps packages under `~/.local/share/nwp-workstation/desktop` on Linux to avoid slow cross-filesystem writes. Elsewhere it uses `.nwp-linux`. The installer creates a private project environment with the agent profile, including the scientific viewer. No model weights are downloaded. Leave the launcher open and keep its private link local. Close it after the run. The job worker can continue after disconnection.

On Windows, local model access from WSL uses Windows curl.exe on PATH. A Linux-hosted model needs no Windows bridge. If the setup page does not appear, check browser integration and WSL localhost forwarding. Keep outputs on the Linux filesystem. The default directory is `~/nwp-experiments`. Each cycle cache lives under `gfs/YYYYMMDDTHHZ` there unless you set NWP_GFS_CACHE to a dedicated cache root. Cache retention is manual. Keep sufficient free space.

## Viewer and other profiles

For the recommended science profile, run `open.cmd` on Windows or `sh open.sh` on Linux. The first launch runs setup. Run setup again to change profiles or upgrade an existing installation.

The viewer works on its own. The numerical runner uses an external Linux WRF and WPS installation. Start with the smallest profile that fits your task. All profiles include the offline planner, verification and command-line job manager.

|Profile|Additional packages|
|---|---|
|viewer|Local browser, FastAPI, NetCDF, Matplotlib and animation|
|science|Viewer plus MetPy for Skew-T|
|wrf|Science workstation and Linux installation path prompts|
|agent|Science plus MCP without a mandatory model|
|full|Agent plus testing tools|

### Windows

Use setup.cmd from an extracted archive or clone. The PowerShell entry point checks Python, lists installed WSL distributions and can offer a per-user Python install via winget. It requires Python 3.11 or newer. If local execution policy blocks scripts, use the manual Python installation below. Do not weaken machine policy.

Run `setup.cmd check` for a diagnostic. Choose wrf to enter an installed Ubuntu distribution or request [WSL installation](https://learn.microsoft.com/en-us/windows/wsl/basic-commands). A Windows restart, elevated approval and a new Ubuntu account may be necessary. Check WSL version 2 with `wsl --list --verbose`. If you have several distributions, open the intended Ubuntu terminal directly. A checkout on Linux storage usually installs faster.

After the viewer install run `.nwp-win\Scripts\nwp.exe start --open` from the repository. For simulations launch from Ubuntu using the Linux executable. Windows and Linux environments are independent. Do not place Linux history files on a Windows-mounted filesystem.

### Linux

Run `./install --check` or `sh install --check`. The wizard can offer apt for missing Python and venv on Debian-family Linux. Use `./install wrf` for the WRF path checks or `./install agent` to include MCP. The Linux environment is .nwp-linux. Repeat setup to add optional packages. Unattended example `./install full --yes` installs Python dependencies without the interactive demo or compiler installation.

If required, Ubuntu users may opt into an apt prompt for conventional compiler, MPI, HDF5, NetCDF and GRIB development prerequisites. Verify compiler and MPI compatibility with the exact solver release. No automatic model compilation, third-party licence acceptance or geography download. Follow the linked official build instructions in [the model guide](wrf.md). The wizard accepts existing installation directories, saves their paths to ~/.config/nwp-workstation/installations.json when absent, and respects explicit exported variables first. Use a writable Linux experiment root and a trusted software tree.

### Manual Python installation

In a fresh virtual environment use Python 3.11+ and run one of the commands below from the source directory. On Windows create the environment with `py -3.12 -m venv .venv` and use `.venv\Scripts\python.exe` in place of python. On Linux use `python3 -m venv .venv` and `. .venv/bin/activate`.

```sh
python -m pip install '.'
python -m pip install '.[viewer]'
python -m pip install '.[viewer,science]'
python -m pip install '.[viewer,science,agent,test]'
```

A downloaded wheel includes the Python package, HTML and geographic outlines. Use the source archive for example files and setup scripts. Python installation requires access to PyPI unless using a local wheelhouse. The viewer and computation work offline with supplied data.

### Troubleshooting

`nwp doctor` reports RAM, CPU count, storage, platform, WSL, executable and path indicators. Presence does not verify binary compatibility. Check the actual experiment disk separately. Use `nwp start --port 8940` if the default port is occupied. The workstation uses untrusted-input-sensitive native libraries. Only open data you trust.
