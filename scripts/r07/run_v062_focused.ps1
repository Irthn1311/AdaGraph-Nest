param(
    [Parameter(Mandatory=$true)][string]$Workspace,
    [Parameter(Mandatory=$true)][string]$Runner
)

$ErrorActionPreference = 'Stop'
$workspaceRoot = (Resolve-Path -LiteralPath $Workspace).Path
$runnerRoot = (Resolve-Path -LiteralPath $Runner).Path
$private = Join-Path $workspaceRoot 'experiments/V062/A2/private'
$py = Join-Path $workspaceRoot 'environments/python-reference/.venv/Scripts/python.exe'
$lock = Join-Path $workspaceRoot 'experiments/v06-benchmark.lock'
$warmBuild = @(Get-ChildItem -LiteralPath "$workspaceRoot/experiments/V062/a2-warm-build-final" -Recurse -Filter v062_warm.exe)
if ($warmBuild.Length -ne 1) { throw 'Expected exactly one previously measured warm executable' }
$env:PYTHONPATH = Join-Path $runnerRoot 'src'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:RAYON_NUM_THREADS = '1'

function Invoke-Study([string[]]$Arguments) {
    & $py @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Focused study failed with exit code $LASTEXITCODE" }
}

Push-Location -LiteralPath $runnerRoot
try {
    $fixture = Join-Path $private 'orientation-fixture'
    if (!(Test-Path -LiteralPath "$fixture/witness.json")) {
        Invoke-Study @('scripts/r07/v062_orientation_fixture.py',$fixture)
    }
    foreach ($phase in 'witness','warm','controlled') {
        $dest = Join-Path $private "focused-$phase"
        $manifest = "$dest.json"
        $slots = if($phase -eq 'warm'){ 4 }else{ 1 }
        $profile = if($phase -eq 'warm'){ 'throughput' }else{ 'controlled' }
        Invoke-Study @('scripts/r07/v062_focused.py','--workspace',$workspaceRoot,'--phase',$phase,'--output',
            $manifest,'--study-binary',$warmBuild[0].FullName,'--fixture',"$fixture/input.json",
            '--choice',"$private/b2-selection.json")
        Invoke-Study @('-u','-m','adagraph_nest.r07.v06_parallel',$manifest,$dest,'--profile',$profile,
            '--workers',"$slots",'--slots',"$slots",'--core-class','performance','--host-lock',$lock)
        Invoke-Study @('scripts/r07/v062_admission_study.py','score','--phase',$dest,'--output',"$dest-aggregate.json")
    }
    Invoke-Study @('scripts/r07/v062_warm/study.py','--backend-path',$warmBuild[0].FullName,
        '--fixture-root',"$workspaceRoot/worktrees/v061-warm-local",
        '--ledger',"$workspaceRoot/experiments/V061/A0-A1/private/factorial12/runs.jsonl",
        '--output',"$workspaceRoot/experiments/V062/a2-warm-conditioned",
        '--slot-lock',$lock,'--affinity','0x3000','--resume')
} finally {
    Pop-Location
}
