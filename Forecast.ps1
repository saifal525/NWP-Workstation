param([switch]$Check)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
Add-Type -AssemblyName System.Windows.Forms
function Show-ForecastMessage([string]$Message) {
    [void][System.Windows.Forms.MessageBox]::Show($Message, 'NWP Workstation')
}
function Confirm-ForecastStep([string]$Message) {
    return [System.Windows.Forms.MessageBox]::Show($Message, 'NWP Workstation', 'YesNo', 'Question') -eq 'Yes'
}
function Get-ForecastGuests {
    if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
        $list = wsl.exe --list --quiet 2>$null
        if ($LASTEXITCODE -eq 0) {
            $list | ForEach-Object { ($_ -replace "`0",'').Trim() } |
                Where-Object { $_ -in 'NWP-Ubuntu-24.04','Ubuntu-24.04','Ubuntu' }
        }
    }
}
function Install-ForecastGuest {
    if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Automatic setup requires x64 Windows 11.' }
    if (!(Get-Command wsl.exe -ErrorAction SilentlyContinue)) { throw 'Install Windows Subsystem for Linux from Microsoft Store, enable Virtual Machine Platform in Windows Features, restart and reopen Forecast.cmd.' }
    if (!(Confirm-ForecastStep 'With WSL2 enabled, download Ubuntu 24.04.5 from Canonical (389 MB) and import a separate NWP-Ubuntu-24.04 environment with a local nwp account? Reserve 60 GiB on the Windows system drive. Existing distributions are left intact.')) { exit 0 }
    $drive = [System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot($env:LOCALAPPDATA))
    if ($drive.AvailableFreeSpace -lt 60GB) { throw 'Free at least 60 GiB on the application data drive.' }
    $base = Join-Path $env:LOCALAPPDATA 'NWP-Workstation'
    $guest = Join-Path $base 'Ubuntu-24.04'
    if (Test-Path -LiteralPath $guest) { throw 'An existing NWP Ubuntu folder requires inspection. It will not be overwritten.' }
    [void][System.IO.Directory]::CreateDirectory($base)
    $image = Join-Path $base 'ubuntu-24.04.5-wsl-amd64.tar.gz'
    if (!(Test-Path -LiteralPath $image)) {
        $part = Join-Path $base ([guid]::NewGuid().ToString()+'.part')
        curl.exe -q --fail --location --proto '=https' --retry 2 --max-filesize 388975696 --output $part 'https://releases.ubuntu.com/24.04/ubuntu-24.04.5-wsl-amd64.wsl'
        if ($LASTEXITCODE -ne 0) { throw 'Ubuntu download failed. Check network access.' }
        Move-Item -LiteralPath $part -Destination $image
    }
    if ((Get-FileHash -LiteralPath $image -Algorithm SHA256).Hash -ne 'bb415d824822c4b878125729af451a5d18fb13d1cf5cbed9a7393ad64ac6039e') { throw 'Ubuntu image failed verification. Import stopped.' }
    wsl.exe --import NWP-Ubuntu-24.04 $guest $image --version 2 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'WSL import failed. Check disk space, Virtual Machine Platform in Windows Features and Windows Subsystem for Linux in Microsoft Store.' }
    wsl.exe -d NWP-Ubuntu-24.04 --exec /usr/sbin/useradd --create-home --shell /bin/bash nwp | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the Linux user.' }
    return 'NWP-Ubuntu-24.04'
}
try {
    $guests = @(Get-ForecastGuests)
    if ($Check) { $guests; exit 0 }
    $distro = @('NWP-Ubuntu-24.04','Ubuntu-24.04','Ubuntu') | Where-Object { $_ -in $guests } | Select-Object -First 1
    if (!$distro) { $distro = Install-ForecastGuest }
    $connection = @('--distribution',$distro)
    if ($distro -eq 'NWP-Ubuntu-24.04') { $connection += @('--user','nwp') }
    wsl.exe @connection --exec /usr/bin/python3 forecast_setup.py
    if ($LASTEXITCODE -ne 0) { throw 'Setup failed. Check Ubuntu 24.04, Python 3.12 and WSL2. See docs/install.md.' }
} catch {
    Show-ForecastMessage $_.Exception.Message
    exit 1
}
