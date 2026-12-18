param(
    [Parameter(Mandatory=$true)][string]$Workspace,
    [Parameter(Mandatory=$true)][string]$Runner,
    [ValidateRange(1,6)][int]$Slots = 6
)

$ErrorActionPreference = 'Stop'
$workspaceRoot = (Resolve-Path -LiteralPath $Workspace).Path
$runnerRoot = (Resolve-Path -LiteralPath $Runner).Path
$private = Join-Path $workspaceRoot 'experiments/V062/A2/private'
$py = Join-Path $workspaceRoot 'environments/python-reference/.venv/Scripts/python.exe'
$lock = Join-Path $workspaceRoot 'experiments/v06-benchmark.lock'
$env:PYTHONPATH = Join-Path $runnerRoot 'src'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:RAYON_NUM_THREADS = '1'

function Invoke-Study([string[]]$Arguments) {
    & $py @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Study command failed with exit code $LASTEXITCODE" }
}

Push-Location -LiteralPath $runnerRoot
try {
    $choicePath = Join-Path $private 'b2-selection.json'
    Invoke-Study @('scripts/r07/v062_admission_study.py','select','--stage',$private,'--output',$choicePath)
    $recipe = (Get-Content -LiteralPath $choicePath -Raw | ConvertFrom-Json).recipe
    $challengers = @('--challenger',"a2-selected=$recipe")
    if (($recipe -split ',') -notcontains 'cache') {
        $challengers += @('--challenger',"a2-combined=$recipe,cache")
    }
    $manifest = Join-Path $private 'b2-team.json'
    $out = Join-Path $private 'b2-team'
    Invoke-Study (@('scripts/r07/v062_campaign.py','freeze-b2','--workspace',$workspaceRoot,'--output',$manifest,
        '--slots',"$Slots",'--cohort',"$private/b2-cohort-team.json",'--seed','206211') + $challengers)
    Invoke-Study @('-u','-m','adagraph_nest.r07.v06_parallel',$manifest,$out,'--profile','throughput',
        '--workers',"$Slots",'--slots',"$Slots",'--core-class','performance','--host-lock',$lock)
    Invoke-Study @('scripts/r07/v062_admission_study.py','score','--phase',$out,'--output',"$private/b2-team-aggregate.json")
} finally {
    Pop-Location
}
