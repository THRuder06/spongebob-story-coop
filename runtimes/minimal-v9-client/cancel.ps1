param([Parameter(Mandatory)][string]$Workspace)
& python -B "$PSScriptRoot/cancel.py" --workspace $Workspace
exit $LASTEXITCODE
