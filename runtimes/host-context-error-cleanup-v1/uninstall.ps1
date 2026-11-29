param([Parameter(Mandatory)][string]$Workspace)
$ErrorActionPreference='Stop'
& python -B "$PSScriptRoot/package.py" uninstall --workspace $Workspace
exit $LASTEXITCODE
