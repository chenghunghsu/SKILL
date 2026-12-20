param([switch]$Apply, [switch]$Adopt)
$ErrorActionPreference = 'Stop'
$Options = @()
if ($Apply) { $Options += '--apply' }
if ($Adopt) { $Options += '--adopt' }
& python -B -X utf8 (Join-Path $PSScriptRoot 'install.py') @Options
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($Apply) {
    & python -B -X utf8 (Join-Path $PSScriptRoot 'doctor.py')
    exit $LASTEXITCODE
}
