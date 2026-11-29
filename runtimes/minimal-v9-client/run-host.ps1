param([Parameter(Mandatory)][string]$Workspace,[Parameter(Mandatory)][string]$ExpectedClient,
      [int]$Seconds=600,[switch]$AllowNativeHost,[switch]$CloudDisabledConfirmed,[switch]$AcceptSharedProfileRisk)
$ErrorActionPreference='Stop'
$argsList=@('-B',"$PSScriptRoot/runtime.py",'host','--workspace',$Workspace,'--expected-client',$ExpectedClient,'--seconds',"$Seconds")
if($AllowNativeHost){$argsList+='--allow-native-host'}
if($CloudDisabledConfirmed){$argsList+='--cloud-disabled-confirmed'}
if($AcceptSharedProfileRisk){$argsList+='--accept-shared-profile-risk'}
& python @argsList
exit $LASTEXITCODE
