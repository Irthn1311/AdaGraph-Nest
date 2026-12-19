param(
    [Parameter(Mandatory=$true)][string]$Workspace,
    [Parameter(Mandatory=$true)][string]$Runner,
    [string]$Controller = (Join-Path $PSScriptRoot '../..')
)

$ErrorActionPreference = 'Stop'
$Workspace = (Resolve-Path -LiteralPath $Workspace).Path
$Runner = (Resolve-Path -LiteralPath $Runner).Path
$Controller = (Resolve-Path -LiteralPath $Controller).Path
$stage = Join-Path $Workspace 'experiments/V063/A3-A4/private'
$python = Join-Path $Workspace 'environments/python-reference/.venv/Scripts/python.exe'
$lock = Join-Path $Workspace 'experiments/v06-benchmark.lock'
$plan = Join-Path $stage 'c4-c5-plan.json'
$library = Join-Path $Workspace 'artifacts/v062-verifier/agn_v062_verifier.dll'
$warmBinary = Join-Path $Workspace 'experiments/V062/a2-warm-build-final/v062_warm.exe'
$teamBinary = Join-Path $stage 'team-native-build/sota_solver.exe'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:RAYON_NUM_THREADS = '1'

function Invoke-Experiment([string[]]$Arguments) {
    & $python @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Campaign command exited with code $LASTEXITCODE" }
}

Write-Output 'Waiting for the integrated 120-second panel to close.'
while ($true) {
    $progress = Get-Content -LiteralPath (Join-Path $stage 'c3-integrated/progress.json') -Raw | ConvertFrom-Json
    if ($progress.status -eq 'complete' -and
        (Test-Path -LiteralPath (Join-Path $stage 'c3-integrated/summary.json')) -and
        (Test-Path -LiteralPath (Join-Path $stage 'c3-integrated/results.csv'))) { break }
    if ($progress.status -match 'aborted|paused') { throw "C3 stopped with status $($progress.status)" }
    Start-Sleep -Seconds 15
}

$env:PYTHONPATH = Join-Path $Controller 'src'
Invoke-Experiment @((Join-Path $Controller 'scripts/r07/v063_followup.py'), '--workspace', $Workspace, '--output', $plan)
$design = Get-Content -LiteralPath $plan -Raw | ConvertFrom-Json
$runnerCommit = (git -C $Runner rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $runnerCommit -ne $design.c3_commit) { throw 'Use the frozen C3 solver checkout for C4 and C5' }

Push-Location -LiteralPath $Runner
try {
    $env:PYTHONPATH = Join-Path $Runner 'src'
    foreach ($item in $design.phases) {
        $out = Join-Path $stage $item.label
        $manifest = "$out.json"
        $freezeArguments = @('scripts/r07/v063_campaign.py', '--workspace', $Workspace, '--output', $manifest,
            '--phase', $item.phase, '--seed', "$($item.seed)", '--verifier-library', $library,
            '--warm-binary', $warmBinary, '--team-native-binary', $teamBinary)
        foreach ($name in $item.cases) { $freezeArguments += @('--case', $name) }
        foreach ($arm in $item.arms) { $freezeArguments += @('--arm', $arm) }
        if ($item.phase -eq 'C4') { $freezeArguments += '--profile-admission' }
        Invoke-Experiment $freezeArguments
        Invoke-Experiment @('-u', '-m', 'adagraph_nest.r07.v06_parallel', $manifest, $out,
            '--profile', $item.profile, '--workers', "$($item.workers)", '--slots', "$($item.workers)",
            '--core-class', 'performance', '--host-lock', $lock)
    }
} finally {
    Pop-Location
}
