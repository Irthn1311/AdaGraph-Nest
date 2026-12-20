param(
    [Parameter(Mandatory = $true)]
    [string] $OutputDirectory,
    [string] $Compiler = 'g++'
)

Set-StrictMode -Version 3.0
$ErrorActionPreference = 'Stop'

$compilerPath = (Get-Command $Compiler -CommandType Application).Source
$compilerVersion = & $compilerPath --version | Select-Object -First 1
if ($LASTEXITCODE -ne 0) { throw 'Unable to identify the C++ compiler' }

$destination = [IO.Directory]::CreateDirectory([IO.Path]::GetFullPath($OutputDirectory)).FullName
$sourceDirectory = Join-Path $PSScriptRoot 'src'
$outputExe = Join-Path $destination 'nestcore-v064.exe'
$flags = @('-O3', '-std=c++14', '-Wall', '-Wextra', '-Wpedantic', '-static')
& $compilerPath @flags (Join-Path $sourceDirectory 'main.cpp') '-o' $outputExe
if ($LASTEXITCODE -ne 0) { throw 'NestCore build failed' }

$outputHash = (Get-FileHash -LiteralPath $outputExe -Algorithm SHA256).Hash.ToLowerInvariant()
$sources = [ordered]@{}
foreach ($source in (Get-ChildItem -LiteralPath $sourceDirectory -File | Sort-Object Name)) {
    $sources[$source.Name] = (Get-FileHash -LiteralPath $source.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
}
$utf8 = [Text.UTF8Encoding]::new($false)
[IO.File]::WriteAllText((Join-Path $destination 'SHA256SUMS'), "$outputHash  nestcore-v064.exe`n", $utf8)
$receipt = [ordered]@{
    upstream_commit = 'fd69e1b1f7e53239e8779e394c378699c0ade402'
    compiler = $compilerVersion
    compiler_path = $compilerPath
    compiler_sha256 = (Get-FileHash -LiteralPath $compilerPath -Algorithm SHA256).Hash.ToLowerInvariant()
    flags = $flags
    source_sha256 = $sources
    binary = 'nestcore-v064.exe'
    binary_sha256 = $outputHash
}
[IO.File]::WriteAllText((Join-Path $destination 'build-receipt.json'),
    ($receipt | ConvertTo-Json -Depth 4) + "`n", $utf8)
Write-Output "$outputHash  $outputExe"
