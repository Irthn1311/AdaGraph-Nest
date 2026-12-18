param(
    [Parameter(Mandatory = $true)][string]$Workspace,
    [Parameter(Mandatory = $true)][string]$LearnerCheckout,
    [Parameter(Mandatory = $true)][int]$CoordinatorPid,
    [Parameter(Mandatory = $true)][long]$AnalysisAffinityMask
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Workspace).Path
$learner = (Resolve-Path -LiteralPath $LearnerCheckout).Path
$stage = Join-Path $root 'experiments/V06'
$summary = Join-Path $stage 'screen-v06-full/summary.json'
$work = Join-Path $stage 'fullscreen-learning'
if ($CoordinatorPid) {
    $initial = Get-Process -Id $CoordinatorPid -ErrorAction SilentlyContinue
    $controller = Get-CimInstance Win32_Process -Filter "ProcessId=$CoordinatorPid"
    if ($controller -and $controller.CommandLine -notlike '*run_v06_campaign.ps1*') { throw 'Unexpected coordinator PID' }
}

while (!(Test-Path -LiteralPath $summary) -or (Get-Content -LiteralPath $summary -Raw | ConvertFrom-Json).status -ne 'complete') {
    if (!$CoordinatorPid) { throw 'The full screen has not closed' }
    $current = Get-Process -Id $CoordinatorPid -ErrorAction SilentlyContinue
    if (!$current -or !$initial -or $current.StartTime -ne $initial.StartTime) { throw 'Campaign stopped before the full screen closed' }
    Start-Sleep -Seconds 30
}
if (Test-Path -LiteralPath "$work/fullscreen-learning-aggregate.json") { exit 0 }
$env:PYTHONPATH = Join-Path $learner 'src'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:AGN_V06_FIT_CPU = $AnalysisAffinityMask.ToString()
$env:AGN_V06_FIT_SCRIPT = Join-Path $learner 'scripts/r07/v06_fullscreen_learning.py'
$python = Join-Path $root 'environments/python-reference/.venv/Scripts/python.exe'
@'
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import runpy
import sys

api = ctypes.WinDLL("kernel32", use_last_error=True)
api.GetCurrentProcess.restype = wintypes.HANDLE
api.SetProcessAffinityMask.argtypes = (wintypes.HANDLE, ctypes.c_size_t)
mask = int(os.environ["AGN_V06_FIT_CPU"])
if not api.SetProcessAffinityMask(api.GetCurrentProcess(), mask):
    raise ctypes.WinError(ctypes.get_last_error())
entrypoint = Path(os.environ["AGN_V06_FIT_SCRIPT"])
sys.path.insert(0, str(entrypoint.parent))
sys.argv[0] = str(entrypoint)
runpy.run_path(str(entrypoint), run_name="__main__")
'@ | & $python - --stage $stage --inventory "$root/experiments/V05/data/official-enriched/official-all-ranked.json" --output $work
if ($LASTEXITCODE -ne 0) { throw "Full-screen fitting failed with exit code $LASTEXITCODE" }
