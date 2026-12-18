param(
    [Parameter(Mandatory = $true)][string]$Workspace,
    [Parameter(Mandatory = $true)][string]$RunnerCheckout,
    [int]$LadderPid
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Workspace).Path
$runner = (Resolve-Path -LiteralPath $RunnerCheckout).Path
$stage = Join-Path $root 'experiments/V061/A0-A1/private'
$python = Join-Path $root 'environments/python-reference/.venv/Scripts/python.exe'
$measure = Join-Path $runner 'scripts/r07/v061_measure.py'
$env:PYTHONPATH = Join-Path $runner 'src'
$env:PYTHONUNBUFFERED = '1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:RAYON_NUM_THREADS = '1'

function Invoke-Checked([string[]]$Arguments) {
    & $python @Arguments
    if ($LASTEXITCODE) { throw "Research command exited with $LASTEXITCODE" }
}

if ($LadderPid) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$LadderPid"
    if ($process -and ($process.CommandLine -notlike '*run_v061_horizons.ps1*' -or $process.CommandLine -notlike '*-LadderOnly*')) {
        throw 'PID is outside the ladder replay'
    }
    while (Get-Process -Id $LadderPid -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 15 }
}

Push-Location -LiteralPath $runner
try {
    foreach ($seconds in 120,300) {
        Invoke-Checked @($measure,'compare-tranches','--first',"$stage/horizon$seconds",'--second',"$stage/horizon$seconds-ladder",
                         '--output',"$stage/horizon$seconds-paired-aggregate.json")
    }
    $manifest = Join-Path $stage 'anytime-factorial30.json'
    $dest = Join-Path $stage 'anytime-factorial30'
    $summary = Join-Path $dest 'summary.json'
    if (!(Test-Path -LiteralPath $summary) -or (Get-Content -LiteralPath $summary -Raw | ConvertFrom-Json).status -ne 'complete') {
        Invoke-Checked @($measure,'replay-factorial','--workspace',$root,'--phase',"$stage/ablation30",'--output',$manifest,'--discrete')
        Write-Output "$(Get-Date -Format o) Launching the anytime engine/domain replay"
        Invoke-Checked @('-u','-m','adagraph_nest.r07.v06_parallel',$manifest,$dest,'--profile','throughput',
            '--workers','6','--slots','6','--core-class','performance','--host-lock',"$root/experiments/v06-benchmark.lock")
    }
    Invoke-Checked @($measure,'compare-tranches','--first',"$stage/ablation30",'--second',$dest,'--anchor','cardinal-direct',
                     '--output',"$stage/anytime-factorial30-aggregate.json")
} finally { Pop-Location }
