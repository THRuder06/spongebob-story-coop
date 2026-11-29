param([Parameter(Mandatory=$true)][string]$SdkRoot)
$ErrorActionPreference='Stop'
$sdk=(Resolve-Path -LiteralPath $SdkRoot).Path
$env:INCLUDE="$sdk/VC/include;$sdk/SDK/include/ucrt;$sdk/SDK/include/shared;$sdk/SDK/include/um"
$env:LIB="$sdk/VC/lib;$sdk/SDK/lib"
Push-Location $PSScriptRoot
try {
    & "$sdk/VC/bin/cl.exe" /nologo /LD /MT /O2 /EHsc /W4 /WX camera.cpp /Fe:camera.dll /Fo:camera.obj /link /MACHINE:X64 kernel32.lib
    if($LASTEXITCODE -ne 0){throw 'Compile failed'}
    & "$sdk/VC/bin/cl.exe" /nologo /MT /O2 /EHsc /W4 /WX policy_tests.cpp /Fe:policy-tests.exe /Fo:policy-tests.obj /link /MACHINE:X64
    if($LASTEXITCODE -ne 0){throw 'Policy compile failed'}
    & ./policy-tests.exe
    if($LASTEXITCODE -ne 0){throw 'Policy tests failed'}
    Get-FileHash camera.dll
} finally {Pop-Location}
