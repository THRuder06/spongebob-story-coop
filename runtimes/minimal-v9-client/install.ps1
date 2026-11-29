param([Parameter(Mandatory)][string]$GameDirectory,[Parameter(Mandatory)][string]$Workspace,
      [Parameter(Mandatory)][string]$SteamUserdata,[Parameter(Mandatory)][string]$UE4SSArchive,
      [switch]$ReuseExistingCopy)
$ErrorActionPreference='Stop'
$installArgs=@('-B',"$PSScriptRoot/package.py",'install','--game',$GameDirectory,'--workspace',$Workspace,'--steam-userdata',$SteamUserdata,'--ue4ss-zip',$UE4SSArchive)
if($ReuseExistingCopy){$installArgs+=@('--existing-copy',(Join-Path $Workspace 'dev-game'))}
& python @installArgs
exit $LASTEXITCODE
