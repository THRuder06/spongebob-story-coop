param([Parameter(Mandatory)][string]$Workspace,[Parameter(Mandatory)][string]$Ticket,
      [Parameter(Mandatory)][string]$ExpectedHost,[int]$Seconds=240,
      [switch]$AllowNativeJoin,[switch]$CloudDisabledConfirmed,[switch]$AcceptSharedProfileRisk)
$ErrorActionPreference='Stop'
$argsList=@('-B',"$PSScriptRoot/runtime.py",'client','--workspace',$Workspace,'--ticket',$Ticket,'--expected-host',$ExpectedHost,'--seconds',"$Seconds")
if($AllowNativeJoin){$argsList+='--allow-native-join'}
if($CloudDisabledConfirmed){$argsList+='--cloud-disabled-confirmed'}
if($AcceptSharedProfileRisk){$argsList+='--accept-shared-profile-risk'}
& python @argsList
exit $LASTEXITCODE
