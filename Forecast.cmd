@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -Command "try { & '.\Forecast.ps1' } catch { Add-Type -AssemblyName System.Windows.Forms; [void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'NWP Workstation') }"
