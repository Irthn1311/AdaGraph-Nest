param(
    [Parameter(Mandatory = $true)][string]$Workspace,
    [Parameter(Mandatory = $true)][string]$RunnerCheckout,
    [int]$AblationPid,
    [switch]$LadderOnly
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

if ($AblationPid) {
    $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$AblationPid"
    $expected = if ($LadderOnly) { '*run_v061_horizons.ps1*' } else { '*v06_parallel*ablation30*' }
    if ($owner -and $owner.CommandLine -notlike $expected) { throw 'PID is outside the A0–A1 campaign' }
    while (Get-Process -Id $AblationPid -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 15 }
}

Push-Location -LiteralPath $runner
try {
    if ($LadderOnly) {
        foreach ($budget in 120,300) {
            $name = "horizon$budget-ladder"
            $dest = Join-Path $stage $name
            $manifest = Join-Path $stage "$name.json"
            $summary = Join-Path $dest 'summary.json'
            if (!(Test-Path -LiteralPath $summary) -or (Get-Content -LiteralPath $summary -Raw | ConvertFrom-Json).status -ne 'complete') {
                Invoke-Checked @($measure,'replay-ladder','--workspace',$root,'--phase',"$stage/horizon$budget",'--output',$manifest)
                Write-Output "$(Get-Date -Format o) Launching $name in its own tranche using the matching physical profile"
                Invoke-Checked @('-u','-m','adagraph_nest.r07.v06_parallel',$manifest,$dest,'--profile','throughput',
                    '--workers','6','--slots','6','--core-class','performance','--host-lock',"$root/experiments/v06-benchmark.lock")
            }
            Invoke-Checked @($measure,'score','--phase',$dest,'--output',"$stage/$name-aggregate.json")
        }
        return
    }
    $phase = Join-Path $stage 'ablation30'
    $aggregate = Join-Path $stage 'ablation30-aggregate.json'
    Invoke-Checked @($measure,'score','--phase',$phase,'--output',$aggregate)
    $freeze = Join-Path $stage 'horizon-selection.json'
    Invoke-Checked @($measure,'select','--phase',$phase,'--output',$freeze)
    $chosen = (Get-Content -LiteralPath $freeze -Raw | ConvertFrom-Json).challenger
    $option = if ($chosen -eq 'cardinal-direct') { @('--recipes','cardinal:direct') } else { @('--adaptive',$chosen) }
    foreach ($budget in 120,300) {
        $name = "horizon$budget"
        $dest = Join-Path $stage $name
        $manifest = Join-Path $stage "$name.json"
        $summary = Join-Path $dest 'summary.json'
        if (!(Test-Path -LiteralPath $summary) -or (Get-Content -LiteralPath $summary -Raw | ConvertFrom-Json).status -ne 'complete') {
            Invoke-Checked (@($measure,'freeze','--workspace',$root,'--output',$manifest,'--phase','anytime',
                  '--seconds',"$budget",'--cases',"$stage/CASE_MANIFEST.json") + $option)
            Write-Output "$(Get-Date -Format o) Launching $name on six matched P slots ($chosen)"
            Invoke-Checked @('-u','-m','adagraph_nest.r07.v06_parallel',$manifest,$dest,'--profile','throughput',
                  '--workers','6','--slots','6','--core-class','performance','--host-lock',"$root/experiments/v06-benchmark.lock")
        }
        Invoke-Checked @($measure,'score','--phase',$dest,'--output',"$stage/$name-aggregate.json")
    }
} finally { Pop-Location }
