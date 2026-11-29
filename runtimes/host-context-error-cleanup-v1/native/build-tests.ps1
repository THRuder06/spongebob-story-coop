param([Parameter(Mandatory=$true)][string]$SdkRoot)
$ErrorActionPreference='Stop'
$sdk=(Resolve-Path -LiteralPath $SdkRoot).Path
$env:INCLUDE="$sdk/VC/include;$sdk/SDK/include/ucrt;$sdk/SDK/include/shared;$sdk/SDK/include/um"
$env:LIB="$sdk/VC/lib;$sdk/SDK/lib"
Push-Location $PSScriptRoot
try {
    & "$sdk/VC/bin/cl.exe" /nologo /MT /O2 /EHsc /W4 /WX admission_tests.cpp /Fe:admission-tests.exe /Fo:admission-tests.obj /link /MACHINE:X64
    if($LASTEXITCODE -ne 0){throw 'Compile failed'}
    & ./admission-tests.exe
    if($LASTEXITCODE -ne 0){throw 'Tests failed'}
} finally {Pop-Location}
