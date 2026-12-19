$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$outExe = Join-Path $scriptDir "nest_solver.exe"
$mainCpp = Join-Path $scriptDir "src\main.cpp"

Write-Host "Building $outExe ..."
g++ -O3 -std=c++14 -Wall -Wextra $mainCpp -o $outExe
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Build succeeded: $outExe"
