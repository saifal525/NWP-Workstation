param([ValidateSet('viewer','science','agent','full','wrf','check')][string]$ProfileName,[switch]$Yes)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!$ProfileName) {
  $ProfileName=Read-Host 'Choose science (default), viewer, agent, full, wrf (WSL2), or check'
  if (!$ProfileName){$ProfileName='science'}
}
if ($ProfileName -eq 'wrf') {
  $distros=@(wsl.exe --list --quiet 2>$null | ForEach-Object {($_ -replace "`0",'').Trim()} | Where-Object {$_ -like 'Ubuntu*'})
  if (!$distros.Count) {
    if ((Read-Host 'Install Ubuntu 24.04 with WSL? Requires Windows approval and possibly restart [y/N]') -eq 'y') {
      wsl.exe --install -d Ubuntu-24.04
    }
    Write-Output 'Complete Ubuntu setup, then restart setup.cmd.'
    exit 1
  }
  $distro=$distros[0]
  Write-Output "Using $distro for the Linux installation. Use the Linux home filesystem for experiments."
  $arguments=@('-d',$distro,'--','sh','install','wrf')
  if ($Yes){$arguments+='--yes'}
  wsl.exe @arguments
  exit $LASTEXITCODE
}
function Find-NwpPython {
  foreach ($candidate in @('py.exe','python.exe')) {
    if (Get-Command $candidate -ErrorAction SilentlyContinue) {
      $exe=& $candidate -c "import sys; print(sys.executable if sys.version_info >= (3,11) else '')" 2>$null
      if ($LASTEXITCODE -eq 0 -and $exe){return $exe}
    }
  }
}
$python=Find-NwpPython
if (!$python) {
  if ($ProfileName -ne 'check' -and (Get-Command winget.exe -ErrorAction SilentlyContinue) -and (Read-Host 'Install Python 3.12 from winget for this user? [y/N]') -eq 'y') {
    winget.exe install --exact --id Python.Python.3.12 --scope user
    $python=Find-NwpPython
  }
  if (!$python){throw 'Install Python 3.12 from python.org and reopen setup.cmd'}
}
if ($ProfileName -eq 'check') { & $python first_run.py --check; exit $LASTEXITCODE }
$arguments=@('first_run.py',$ProfileName)
if ($Yes){$arguments+='--yes'}
& $python @arguments
exit $LASTEXITCODE
