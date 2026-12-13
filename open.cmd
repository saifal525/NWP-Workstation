@echo off
cd /d "%~dp0"
if not exist ".nwp-win\Scripts\nwp.exe" (
  call setup.cmd science
  exit /b
)
".nwp-win\Scripts\nwp.exe" start --open
if errorlevel 1 pause
