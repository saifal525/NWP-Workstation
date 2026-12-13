# Installation and diagnostics

## Browser forecast launcher

Extract the whole release ZIP. The desktop bootstrap is included in the source download. The wheel is for Python users. Automatic setup targets Ubuntu 24.04 x86-64 on a desktop or WSL2 with Python 3.11+ and a browser. Ubuntu 24.04 normally includes Python 3.12.

### Windows 11 x64

Double-click **Forecast.cmd**. Leave its window open during use. You do not need to type commands. Windows must allow the PowerShell launcher. Respect organizational restrictions on downloaded software.

If WSL2 is missing, enable **Virtual Machine Platform** in **Turn Windows features on or off**, install **Windows Subsystem for Linux** through Microsoft Store and restart Windows when requested. Windows may require administrator approval. Hardware virtualization must be enabled. [Microsoft WSL documentation](https://learn.microsoft.com/en-us/windows/wsl/install)

The launcher looks for NWP-Ubuntu-24.04, Ubuntu-24.04 and Ubuntu. An existing Ubuntu distribution should be initialized and running 24.04 under WSL2. If none are present it offers a separate [Ubuntu image from Canonical](https://releases.ubuntu.com/24.04/) and an application user named nwp. This experimental option requires WSL2. The 389 MB image is verified against a pinned SHA-256 before [import](https://learn.microsoft.com/en-us/windows/wsl/use-custom-distro). Reserve 60 GiB on the drive holding the Linux filesystem. WSL can report more virtual space than physically available.

### Ubuntu desktop

Open **Forecast.sh** using the file manager's **Run as a program** action. Enable this in file properties if necessary. The optional shell equivalent is `sh Forecast.sh`. Use a regular account with a simple Linux home path without spaces and a desktop with PolicyKit authentication. Allow at least 52 GiB free. Aim for 8 GiB of available RAM and four CPU cores for the first small run. Larger domains can need substantially more.

### What setup does

- Checks saved paths, environment variables and the managed installation. **Use installed models** accepts trusted absolute Linux paths. The wizard checks executables, tables and geography indexes.
- **Install and open** installs missing Ubuntu packages with your consent. These include GCC, GNU Fortran, Open MPI, NetCDF, HDF5, csh and Python venv. WSL uses Linux administrator privileges for apt. Native Ubuntu uses a system authorization dialog. The browser never collects passwords.
- Retrieves WRF 4.7.1, WPS 4.7.0 and the UCAR high-resolution mandatory geography archive, about 2.9 GB combined. It verifies byte counts and SHA-256 before extraction. It builds distributed-memory WRF and serial WPS with GRIB2 support. The managed build adjusts the WRF Makefile so GNU ar can recreate the internal I/O library during the diffwrf step. No solver physics is changed.
- Installs the Python agent profile including the scientific viewer. No language model is installed or required. In **Run forecast**, select a center and **Prepare a small forecast**. Check the grid and budget before starting. The six-hour GFS example needs roughly 1 GiB of inputs.

### Reopening, repair and storage

Reopen the same launcher and use the detected folders. Check `~/.local/share/nwp-workstation/solver/build.log` if compilation fails. Correct low disk space, network or package issues and retry setup. Completed components are reused. Incomplete builds remain under the managed solver directory for inspection. A checksum mismatch stops extraction. Check for a newer release before retrying changed upstream files.

The managed solver lives under `~/.local/share/nwp-workstation/solver`. Its verified tar archives can be removed after successful setup to recover about 2.9 GB. Keep compiled trees and extracted geography. The CLI and MCP server can also use the saved paths. Explicit environment variables and prior installations.json entries take precedence for CLI use. Preferences live in `~/.config/nwp-workstation/forecast.json`. Windows-mounted projects keep Python packages in `~/.local/share/nwp-workstation/desktop`. Linux-local projects use `.nwp-linux`. Keep the setup link private.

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

If required, Ubuntu users may opt into an apt prompt for conventional compiler, MPI, HDF5, NetCDF and GRIB development prerequisites. Verify compiler and MPI compatibility with the exact solver release. These command-line profiles leave compilation and geography to the operator. Use the Forecast launcher for automation. Follow the linked official build instructions in [the model guide](wrf.md). The wizard accepts existing installation directories, saves their paths to ~/.config/nwp-workstation/installations.json when absent, and respects explicit exported variables first. Use a writable Linux experiment root and a trusted software tree.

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
