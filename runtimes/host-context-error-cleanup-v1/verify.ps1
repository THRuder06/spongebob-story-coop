param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference='Stop'
& python -B "$PSScriptRoot/package.py" verify --workspace $Workspace
exit $LASTEXITCODE
