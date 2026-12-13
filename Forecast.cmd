@echo off
cd /d "%~dp0"
wsl.exe --exec python3 forecast_setup.py
if errorlevel 1 (
  echo Use an initialized Ubuntu WSL2 default distribution with Python 3.11+ and venv. See docs/install.md.
  pause
)
