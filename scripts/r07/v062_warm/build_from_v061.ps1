param(
    [Parameter(Mandatory)] [string] $PocBuild,
    [Parameter(Mandatory)] [string] $Output,
    [Parameter(Mandatory)] [string] $VcVars64
)
$ErrorActionPreference = 'Stop'
$PocBuild = (Resolve-Path -LiteralPath $PocBuild).Path
$VcVars64 = (Resolve-Path -LiteralPath $VcVars64).Path
$Output = [IO.Path]::GetFullPath($Output)
$pathBoundary = $PocBuild.TrimEnd('\') + '\'
if ($Output.Equals($PocBuild, [StringComparison]::OrdinalIgnoreCase) -or
    $Output.StartsWith($pathBoundary, [StringComparison]::OrdinalIgnoreCase) -or
    (Test-Path -LiteralPath $Output)) {
    throw 'Output must be a fresh directory separate from the v061 build.'
}
[xml] $project = Get-Content -Raw -LiteralPath (Join-Path $PocBuild 'v061_warm_probe.vcxproj')
$config = $project.Project.ItemDefinitionGroup | Where-Object { $_.Condition -match '==''Release\|x64''' }
$includes = @($config.ClCompile.AdditionalIncludeDirectories -split ';' | Where-Object { $_ -notmatch '^%' })
$source = $includes[0] | Split-Path -Parent
if ((git -C $source rev-parse HEAD) -ne '43062ab1acda30b605fb406e0318a6a2eee1dbb0' -or
    (git -C $source status --porcelain)) {
    throw 'Expected a clean upstream checkout at 43062ab.'
}
$libs = @($config.Link.AdditionalDependencies -split ';' | ForEach-Object {
    if ($_ -match '\\') { (Resolve-Path -LiteralPath (Join-Path $PocBuild $_)).Path }
    else { $_ }
})
if (!$includes -or !$libs -or !$config.Link.AdditionalDependencies.Contains('PackingSolver_irregular.lib')) {
    throw 'The v061 Release x64 link inputs were not found.'
}
New-Item -ItemType Directory $Output | Out-Null
$exe = Join-Path $Output 'v062_warm.exe'
$obj = Join-Path $Output 'v062_warm.obj'
$cpp = Join-Path $PSScriptRoot 'v062_warm.cpp'
$rsp = Join-Path $Output 'build.rsp'
$batch = Join-Path $Output 'build.cmd'
$argsList = @('/nologo','/O2','/EHsc','/MT','/DNDEBUG','/std:c++17',"/Fe:`"$exe`"","/Fo:`"$obj`"","`"$cpp`"")
$argsList += @($includes | ForEach-Object { "/I`"$_`"" })
$argsList += '/link'
$argsList += @($libs | ForEach-Object { "`"$_`"" })
$argsList | Set-Content -Encoding ascii -LiteralPath $rsp
$libs | Where-Object { [IO.Path]::IsPathRooted($_) } | ForEach-Object { Get-FileHash -LiteralPath $_ } |
    ConvertTo-Json | Set-Content -Encoding ascii -LiteralPath (Join-Path $Output 'libraries.json')
@("@call `"$VcVars64`"", '@if errorlevel 1 exit /b 1', "@cl.exe @`"$rsp`"") |
    Set-Content -Encoding ascii -LiteralPath $batch
Push-Location -LiteralPath $Output
try {
    & cmd.exe /d /c $batch
    if ($LASTEXITCODE -ne 0) { throw "Compiler or linker exited $LASTEXITCODE" }
} finally {
    Pop-Location
}
Get-FileHash -LiteralPath $exe
