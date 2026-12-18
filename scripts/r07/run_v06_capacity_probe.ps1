param(
    [Parameter(Mandatory = $true)][string]$Workspace,
    [Parameter(Mandatory = $true)][string]$ProbeCheckout,
    [Parameter(Mandatory = $true)][string]$CapacityCheckout,
    [Parameter(Mandatory = $true)][int]$CoordinatorPid,
    [int]$TrancheSeconds = 1200,
    [long]$AdmissionMiB = 320,
    [switch]$DeferFullCampaign
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Workspace).Path
$analysis = (Resolve-Path -LiteralPath $ProbeCheckout).Path
$capacity = (Resolve-Path -LiteralPath $CapacityCheckout).Path
$stage = Join-Path $root 'experiments/V06'
$output = Join-Path $stage 'capacity-probe'
$python = Join-Path $root 'environments/python-reference/.venv/Scripts/python.exe'
$shellExe = (Get-Command powershell.exe).Source
$source = Join-Path $analysis 'scripts/r07/v06_capacity_probe.py'
$hostLock = Join-Path $root 'experiments/v06-benchmark.lock'
$masksOption = '--slot-masks'
$admissionOption = '--admission-memory-bytes'
$env:PYTHONUNBUFFERED = '1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:RAYON_NUM_THREADS = '1'
$env:PYTHONPATH = Join-Path $capacity 'src'

function Invoke-Python([string[]]$Arguments) {
    Push-Location $capacity
    try {
        & $python @Arguments
        if ($LASTEXITCODE) { throw "Capacity probe command returned $LASTEXITCODE" }
    } finally { Pop-Location }
}

function Start-Helper([string]$Script, [string[]]$Parameters, [string]$LogName) {
    $parametersQuoted = @($Parameters | ForEach-Object { if ($_ -match '\s') { '"{0}"' -f $_ } else { $_ } })
    Start-Process -FilePath $shellExe -ArgumentList (@('-NoLogo','-NoProfile','-NonInteractive','-File',('"{0}"' -f $Script)) + $parametersQuoted) `
        -WindowStyle Hidden -WorkingDirectory $root -RedirectStandardOutput "$stage/$LogName.stdout" `
        -RedirectStandardError "$stage/$LogName.stderr" -PassThru
}

function Start-Production {
    $code = Join-Path $root 'worktrees/v06-campaign-runner'
    $evidence = Join-Path $root 'worktrees/v06-evidence-study-final'
    $timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $coordinator = Start-Helper "$code/scripts/r07/run_v06_campaign.ps1" `
        @('-Workspace',$root,'-RunnerCheckout',$code,'-TrancheSeconds',"$TrancheSeconds") "campaign-capacity-$timestamp"
    $runPid = $coordinator.Id
    Set-Content -Encoding Ascii -LiteralPath "$output/resume-receipt.json" -Value (@{
        pid=$runPid; resumed_at=(Get-Date -Format o); campaign_log="campaign-capacity-$timestamp";
        campaign_source=(git -C $code rev-parse HEAD)
    } | ConvertTo-Json -Compress)
    $null = Start-Helper "$evidence/scripts/r07/finalize_v06_campaign.ps1" `
        @('-Workspace',$root,'-AnalysisCheckout',$evidence,'-StudyCheckout',(Join-Path $root 'worktrees/v06-study-runner'),
          '-CoordinatorPid',"$runPid",'-Publish') "closeout-capacity-$timestamp"
    $null = Start-Helper "$evidence/scripts/r07/fit_v06_after_screen.ps1" `
        @('-Workspace',$root,'-LearnerCheckout',(Join-Path $root 'worktrees/v06-fullscreen-learner-audit'),
          '-CoordinatorPid',"$runPid",'-AnalysisAffinityMask','262144') "fullscreen-fit-capacity-$timestamp"
    $null = Start-Helper "$evidence/scripts/r07/v06_host_samples.ps1" `
        @('-Stage',$stage,'-CoordinatorPid',"$runPid",'-IntervalSeconds','180','-MonitorAffinityMask','524288') "host-capacity-$timestamp"
    Write-Output "$(Get-Date -Format o) Frozen campaign restarted as PID $runPid"
}

$helpText = & $python -m adagraph_nest.r07.v06_parallel --help
if ($LASTEXITCODE -or $MasksOption -notin (($helpText -join ' ') -split '\s+') -or $AdmissionOption -notin (($helpText -join ' ') -split '\s+')) {
    throw 'Capacity runner lacks the requested CLI options'
}
Invoke-Python @($source,'freeze','--workspace',$root,'--runner',$capacity,'--output',$output)

$inventory = Get-Content -LiteralPath "$stage/host-inventory.json" -Raw | ConvertFrom-Json
$tiers = $inventory.cores | Group-Object efficiency_class | Sort-Object { [int]$_.Name } -Descending
$coreP = @($tiers[0].Group)
$coreE = @($tiers[1].Group)
function Get-LogicalMasks($Cores, [bool]$AllThreads) {
    foreach ($entry in $Cores) {
        for ($bit=0; $bit -lt 63; $bit++) {
            $flag = [long]1 -shl $bit
            if ([long]$entry.mask -band $flag) { $flag; if (!$AllThreads) { break } }
        }
    }
}
$oneP = @(Get-LogicalMasks $coreP $false)
$allP = @(Get-LogicalMasks $coreP $true)
$allE = @(Get-LogicalMasks $coreE $true)
if ($oneP.Count -ne 6 -or $allP.Count -ne 12 -or $allE.Count -ne 8) { throw 'Capacity profiles require the verified i7-12700H topology' }
$profiles = [ordered]@{p6=$oneP; all20=($allP+$allE); physical14=($oneP+$allE); p12=$allP}
$phaseName = 'screen-v06-full'
$coordinator = Get-CimInstance Win32_Process -Filter "ProcessId=$CoordinatorPid"
$child = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$CoordinatorPid" | Where-Object {
    $_.Name -eq 'python.exe' -and $_.CommandLine -like '*v06_competitive.py*' -and $_.CommandLine -like '*screen_full*'
})
if (!$coordinator -or $coordinator.CommandLine -notlike '*v06-campaign-runner*run_v06_campaign.ps1*' -or $child.Count -ne 1) {
    throw 'Expected the active official 15-second tranche before handing off the coordinator'
}
Write-Output "$(Get-Date -Format o) Coordinator handoff. Benchmark PID $($child[0].ProcessId) will finish its current tranche."
Stop-Process -Id $CoordinatorPid -ErrorAction Stop
while (Get-Process -Id $child[0].ProcessId -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 10 }
$drained = Get-Content -LiteralPath "$stage/$phaseName/summary.json" -Raw | ConvertFrom-Json
if ($drained.status -notin 'paused_session','complete' -or $drained.active_runs) {
    throw 'Official tranche must close and report zero active runs before calibration'
}
$drained | ConvertTo-Json -Depth 5 -Compress | Set-Content -Encoding Ascii -LiteralPath "$output/production-drain.json"

function Invoke-Profile([string]$Name, [string]$Budget, [long[]]$Masks) {
    $phase = Join-Path $output "$Budget/$Name"
    Write-Output "$(Get-Date -Format o) $Budget calibration, $Name, $($Masks.Count) requested logical slots"
    Invoke-Python @('-m','adagraph_nest.r07.v06_parallel',"$output/$Budget.json",$phase,'--profile','throughput',
        '--workers',"$($Masks.Count)",'--slots',"$($Masks.Count)",'--host-lock',$hostLock,
        $MasksOption,($Masks -join ','),$AdmissionOption,"$($AdmissionMiB * 1MB)")
}

try {
    $phaseArgs = @()
    foreach ($name in $profiles.Keys) {
        Invoke-Profile $name 'short' $profiles[$name]
        $phaseArgs += @('--phase',"$output/short/$name")
    }
    Invoke-Python (@($source,'score','--output',"$output/short-comparison.json") + $phaseArgs)
    $next = (Get-Content -LiteralPath "$output/short-comparison.json" -Raw | ConvertFrom-Json).candidate_for_120s
    if ($next) {
        Invoke-Profile $next 'full' $profiles[$next]
        Invoke-Python @($source,'compare-full','--plan',$output,'--phase',"$output/full/$next",'--output',"$output/full-comparison.json")
    }
} finally {
    $bad = Get-ChildItem -LiteralPath $output -Recurse -Filter 'progress.json' -File | Where-Object {
        (Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json).status -like '*cleanup*'
    }
    if ($bad) { throw 'A probe reported unconfirmed cleanup. Audit the process tree before resuming official runs.' }
    if ($DeferFullCampaign) {
        Set-Content -Encoding Ascii -LiteralPath "$output/full-campaign-deferred.json" -Value (@{
            deferred_at=(Get-Date -Format o); reason='competitive development qualification before more full-dataset runs';
            portable_resume='Reuse the frozen campaign runner and existing stage checkpoints.'
        } | ConvertTo-Json -Compress)
        Write-Output "$(Get-Date -Format o) Full-dataset campaign retained at the drained checkpoint for qualification"
    } else {
        Start-Production
    }
}
