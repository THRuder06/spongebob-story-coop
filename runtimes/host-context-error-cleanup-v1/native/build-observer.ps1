param([Parameter(Mandatory=$true)][string]$SdkRoot)
$ErrorActionPreference='Stop'
$sdk=(Resolve-Path -LiteralPath $SdkRoot).Path
$env:INCLUDE="$sdk/VC/include;$sdk/SDK/include/ucrt;$sdk/SDK/include/shared;$sdk/SDK/include/um"
$env:LIB="$sdk/VC/lib;$sdk/SDK/lib"
Push-Location $PSScriptRoot
try {
    & "$sdk/VC/bin/cl.exe" /nologo /LD /MT /O2 /EHsc /W4 /WX result_observer.cpp /Fe:result-observer.dll /Fo:result-observer.obj /link /MACHINE:X64 kernel32.lib
    if($LASTEXITCODE -ne 0){throw 'Compile failed'}
    Get-FileHash result-observer.dll
} finally {Pop-Location}
