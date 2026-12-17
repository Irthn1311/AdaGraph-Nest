param(
    [Parameter(Mandatory=$true)][string]$Workspace,
    [Parameter(Mandatory=$true)][string]$Stage
)

$ErrorActionPreference = 'Stop'
$Workspace = (Resolve-Path -LiteralPath $Workspace).Path
$Stage = (Resolve-Path -LiteralPath $Stage).Path
$repository = Join-Path $Workspace 'worktrees/v05-integration'
$python = Join-Path $Workspace 'environments/python-reference/.venv/Scripts/python.exe'
$env:PYTHONUNBUFFERED = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'

function Invoke-Checked([string]$Label, [scriptblock]$Command) {
    Write-Output "$(Get-Date -Format o) $Label start"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Label exited $LASTEXITCODE" }
    Write-Output "$(Get-Date -Format o) $Label done"
}

Set-Location -LiteralPath $repository
$limit = (Get-Date).AddMinutes(90)
$screenSummary = Join-Path $Stage 'competitive-short-results/summary.json'
Write-Output "$(Get-Date -Format o) Waiting for the active pinned short comparison to close"
while (!(Test-Path -LiteralPath $screenSummary)) {
    if ((Get-Date) -gt $limit) { throw 'The pinned comparison did not emit its closing receipt' }
    Start-Sleep -Seconds 15
}
if ((Get-Content -LiteralPath $screenSummary -Raw | ConvertFrom-Json).status -ne 'complete') {
    throw 'The pinned comparison closed with an incomplete receipt'
}

Invoke-Checked 'Integrate v0.5 compare-and-test source' {
    git merge --ff-only impl/v05-final-integration
}
$env:PYTHONPATH = (Resolve-Path src).Path
$env:AGN_R07_D2_EXE = (Get-ChildItem "$Workspace/backends/packingsolver/43062ab1acda30b605fb406e0318a6a2eee1dbb0" -Filter packingsolver_irregular.exe -Recurse | Select-Object -First 1).FullName
$env:AGN_R07_D3_PYTHON = "$Workspace/environments/w4-backends/.venv/Scripts/python.exe"
$env:AGN_R07_D2_S5_CASE = "$Workspace/datasets/ITHackathon/train/set_000000.json"
$env:AGN_R07_NATIVE_EVIDENCE_DIR = "$Stage/native-correctness"
$env:AGN_R07_I4_I5_CAMPAIGN = "$Workspace/experiments/I4-I5-R07"

Invoke-Checked 'R0.7 source, process and native correctness' {
    & $python -m pytest -q tests/r07
}
Invoke-Checked 'Concavity and upper-bound census on the 1000 official development inputs' {
    & $python scripts/r07/v05_official_eda.py --contest-dir "$Workspace/datasets/ITHackathon/train" --output "$Stage/data/official-enriched"
}
foreach ($phase in 'native_replay','fixed','restricted','mechanism','geometry_screen','collect','fit','policy_screen','full','long','freeze','holdout') {
    Invoke-Checked $phase {
        & $python -u scripts/r07/v05_campaign.py --workspace $Workspace --stage $Stage $phase
    }
}
Invoke-Checked 'Historical stagnation and matched repair replay' {
    & $python -u scripts/r07/v05_diagnosis_replay.py $Workspace $Stage
}
