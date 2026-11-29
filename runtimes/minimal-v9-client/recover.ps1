param([Parameter(Mandatory)][string]$Workspace)
& python -B "$PSScriptRoot/recover.py" --workspace $Workspace
exit $LASTEXITCODE
