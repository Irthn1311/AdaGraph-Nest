param(
    [Parameter(Mandatory = $true)][string]$Workspace,
    [Parameter(Mandatory = $true)][string]$RunnerCheckout,
    [int]$PriorBaselinePid,
    [int]$TrancheSeconds = 1800,
    [string]$HoldoutRegister
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Workspace).Path
$code = (Resolve-Path -LiteralPath $RunnerCheckout).Path
$baselineCode = Join-Path $root 'worktrees/v06-r0-runner'
$stage = Join-Path $root 'experiments/V06'
$python = Join-Path $root 'environments/python-reference/.venv/Scripts/python.exe'
$env:PYTHONUNBUFFERED = '1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:RAYON_NUM_THREADS = '1'

function Invoke-Python([string]$Checkout, [string[]]$Arguments) {
    $env:PYTHONPATH = Join-Path $Checkout 'src'
    Push-Location -LiteralPath $Checkout
    try {
        & $python @Arguments
        if ($LASTEXITCODE -ne 0) { throw "Python returned $LASTEXITCODE in $Checkout" }
    } finally { Pop-Location }
}

function Is-Complete([string]$Name) {
    $path = Join-Path $stage "$Name/summary.json"
    return (Test-Path -LiteralPath $path) -and ((Get-Content -LiteralPath $path -Raw | ConvertFrom-Json).status -eq 'complete')
}

if ($PriorBaselinePid) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$PriorBaselinePid"
    if ($process -and $process.CommandLine -notlike '*v06_baselines.py*') { throw 'Prior PID does not name the baseline coordinator' }
    while (Get-Process -Id $PriorBaselinePid -ErrorAction SilentlyContinue) {
        $first = Join-Path $stage 'full120-baselines/progress.json'
        if ((Test-Path -LiteralPath $first) -and ((Get-Content -LiteralPath $first -Raw | ConvertFrom-Json).completed_runs -gt 0)) {
            New-Item -Path (Join-Path $stage 'pause-baselines.request') -ItemType File -Force | Out-Null
            Write-Output "$(Get-Date -Format o) Baseline batch drain requested after the first completed run"
            break
        }
        Start-Sleep -Seconds 10
    }
    while (Get-Process -Id $PriorBaselinePid -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 10 }
}

$pointFile = Join-Path $stage 'operating-point.json'
if (!(Test-Path -LiteralPath $pointFile)) { throw 'Baseline calibration has no operating point' }
$point = (Get-Content -LiteralPath $pointFile -Raw | ConvertFrom-Json).selected
$script = Join-Path $code 'scripts/r07/v06_competitive.py'
Write-Output "$(Get-Date -Format o) Development ablations start at $($point.workers) worker(s)"
Invoke-Python $code @('-u', $script, $root, $stage, 'development')
Invoke-Python $code @('-u', $script, $root, $stage, 'controlled')

while (!(Is-Complete 'full120-baselines') -or !(Is-Complete 'screen-baselines') -or
       !(Is-Complete 'full120-v06-challengers') -or !(Is-Complete 'screen-v06-full')) {
    foreach ($phase in @(@('full120-v05-baselines','full120-baselines'), @('full-screen-v05-baselines','screen-baselines'))) {
        if (Is-Complete $phase[1]) { continue }
        Invoke-Python $baselineCode @('-u','-m','adagraph_nest.r07.v06_parallel', (Join-Path $stage "$($phase[0]).json"),
          (Join-Path $stage $phase[1]), '--profile','throughput','--workers',(""+$point.workers), '--slots',(""+$point.slots),
          '--host-lock',(Join-Path $root 'experiments/v06-benchmark.lock'), '--session-seconds',(""+$TrancheSeconds))
    }
    Invoke-Python $code @('-u', $script, $root, $stage, 'full_challengers', '--batch-seconds', ("" + $TrancheSeconds))
    Invoke-Python $code @('-u', $script, $root, $stage, 'screen_full', '--batch-seconds', ("" + $TrancheSeconds))
}

Invoke-Python $code @('-u', $script, $root, $stage, 'hard_replay')
if (!$HoldoutRegister) { $HoldoutRegister = Join-Path $stage 'holdout-data/heldout-cases.json' }
if (!(Test-Path -LiteralPath $HoldoutRegister)) {
    throw 'Official cohorts closed. Frozen validation still needs an admitted holdout register.'
}
Invoke-Python $code @('-u', $script, $root, $stage, 'holdout', '--holdout-register', $HoldoutRegister)
