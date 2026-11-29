param([Parameter(Mandatory)][string]$RunDirectory,[Parameter(Mandatory)][string]$OutputZip)
$ErrorActionPreference='Stop'
& python -B "$PSScriptRoot/collect.py" $RunDirectory $OutputZip
exit $LASTEXITCODE
