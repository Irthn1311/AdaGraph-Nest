param(
    [Parameter(Mandatory = $true)][string]$Workspace,
    [Parameter(Mandatory = $true)][string]$AnalysisCheckout,
    [string]$StudyCheckout,
    [int]$CoordinatorPid,
    [switch]$Publish
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Workspace).Path
$analysis = (Resolve-Path -LiteralPath $AnalysisCheckout).Path
$stage = Join-Path $root 'experiments/V06'
$python = Join-Path $root 'environments/python-reference/.venv/Scripts/python.exe'
$env:PYTHONPATH = Join-Path $analysis 'src'
$prior = 'b8222ff694c9f4c41f0046d3e660ad8eba4a1b15'
$publicBranch = 'refs/heads/research/system-v0.6'
$publicTag = 'refs/tags/public-v0.6'

function Invoke-Checked([scriptblock]$Command) {
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "Analysis or release command returned $LASTEXITCODE" }
}

if ($CoordinatorPid) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$CoordinatorPid"
    if ($process -and $process.CommandLine -notlike '*run_v06_campaign.ps1*') { throw 'Prior process is outside this campaign' }
    while (Get-Process -Id $CoordinatorPid -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 30 }
}

foreach ($name in 'full120-baselines','full120-v06-challengers','screen-baselines','screen-v06-full',
                   'hard-cases-repeated-seeds-120','independent-holdout-30','independent-holdout-120') {
    $path = Join-Path $stage "$name/summary.json"
    if (!(Test-Path -LiteralPath $path) -or (Get-Content -LiteralPath $path -Raw | ConvertFrom-Json).status -ne 'complete') {
        throw "Incomplete campaign phase prevents finalization: $name"
    }
}
$registry = Join-Path $stage 'full120-evidence-private'
if (!(Test-Path -LiteralPath "$registry/registry.json")) {
    Invoke-Checked { & $python "$analysis/scripts/r07/v06_registry_merge.py" --stage $stage --output $registry `
        --inventory "$root/experiments/V05/data/official-enriched/official-all-ranked.json" `
        --bounds-ledger "$stage/s14-bounds-census/bounds-cases-private.jsonl" }
}
$studyPlan = Join-Path $stage 's15-action-study-follow-up'
if ($StudyCheckout) {
    $study = (Resolve-Path -LiteralPath $StudyCheckout).Path
    $learner = Join-Path $root 'worktrees/v06-fullscreen-learner-audit'
    $aggregate = Join-Path $stage 'fullscreen-learning/fullscreen-learning-aggregate.json'
    if (!(Test-Path -LiteralPath $aggregate)) {
        Invoke-Checked { & powershell.exe -NoProfile -NonInteractive -File "$analysis/scripts/r07/fit_v06_after_screen.ps1" `
            -Workspace $root -LearnerCheckout $learner -CoordinatorPid 0 -AnalysisAffinityMask 262144 }
    }
    $env:PYTHONPATH = Join-Path $study 'src'
    $env:OMP_NUM_THREADS = '1'
    $env:OPENBLAS_NUM_THREADS = '1'
    $env:RAYON_NUM_THREADS = '1'
    Push-Location -LiteralPath $study
    try {
        if (!(Test-Path -LiteralPath "$studyPlan/study-plan.json")) {
            Invoke-Checked { & $python "$study/scripts/r07/v06_action_study.py" --workspace $root --output $studyPlan }
        }
        foreach ($label in 'short','long') {
            $name = "s15-action-study-$label"
            $destination = Join-Path $stage $name
            $summary = Join-Path $destination 'summary.json'
            if (!(Test-Path -LiteralPath $summary) -or (Get-Content -LiteralPath $summary -Raw | ConvertFrom-Json).status -ne 'complete') {
                Invoke-Checked { & $python -m adagraph_nest.r07.v06_parallel "$studyPlan/s15-$label-private.json" $destination `
                    --profile controlled --core-class performance --workers 1 --slots 1 --host-lock "$root/experiments/v06-benchmark.lock" }
            }
        }
    } finally {
        Pop-Location
        $env:PYTHONPATH = Join-Path $analysis 'src'
    }
}
$landscape = Join-Path $stage 'screen-landscape'
if (!(Test-Path -LiteralPath "$landscape/screen-landscape-aggregate.json")) {
    Invoke-Checked { & $python "$analysis/scripts/r07/v06_screen_landscape.py" --stage $stage --output $landscape `
        --inventory "$root/experiments/V05/data/official-enriched/official-all-ranked.json" `
        --bounds-ledger "$stage/s14-bounds-census/bounds-cases-private.jsonl" --full120-registry "$registry/registry.json" }
}
$bundle = Join-Path $stage 'release-aggregate'
if (!(Test-Path -LiteralPath "$bundle/SHA256SUMS.txt")) {
    $sourceOptions = @()
    if ($StudyCheckout) { $sourceOptions = @('--study-checkout', $study, '--learner-checkout', $learner) }
    Invoke-Checked { & $python "$analysis/scripts/r07/v06_release_evidence.py" --stage $stage `
        --registry "$registry/registry.json" --public-output $bundle @sourceOptions }
}
Copy-Item -LiteralPath "$bundle/REPORT_VI.md" -Destination "$stage/REPORT_VI.md"

$env:AGN_V06_FINAL_STAGE = $stage
@'
from hashlib import sha256
import os
from pathlib import Path

root = Path(os.environ["AGN_V06_FINAL_STAGE"])
catalog = root / "CAMPAIGN_SHA256SUMS.txt"
temporary = catalog.with_suffix(".tmp")
names = {"manifest.json", "provenance.json", "schedule.json", "attempts.jsonl", "runs.jsonl", "summary.json", "matched-quality.json"}
sources = [p for p in root.iterdir() if p.is_file() and p.suffix in {".json", ".jsonl", ".md"}]
for folder in sorted(root.iterdir()):
    if folder.is_dir() and (folder / "summary.json").is_file():
        sources.extend(p for p in folder.iterdir() if p.is_file() and p.name in names)
for name in ("full120-evidence-private", "screen-landscape", "s14-bounds-census", "official-checker", "release-aggregate",
             "fullscreen-learning", "s15-action-study-follow-up"):
    folder = root / name
    if folder.is_dir():
        sources.extend(p for p in folder.iterdir() if p.is_file())
with temporary.open("w", encoding="utf-8", newline="\n") as output:
    for path in sorted(set(sources)):
        digest = sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
        output.write(f"{digest.hexdigest()}  {path.relative_to(root).as_posix()}\n")
temporary.replace(catalog)
'@ | & $python -
if ($LASTEXITCODE -ne 0) { throw 'Private campaign checksum generation failed' }
if (!$Publish) { exit 0 }

$status = git -C $analysis status --porcelain
if ($status) { throw 'The release source checkout is dirty' }
$head = git -C $analysis rev-parse HEAD
$freeze = Get-Content -LiteralPath "$stage/official-finalists-freeze.json" -Raw | ConvertFrom-Json
Invoke-Checked { git -C $analysis merge-base --is-ancestor $freeze.code_commit $head }
$delta = git -C $analysis diff --name-only $freeze.code_commit $head -- src
if ($delta | Where-Object { $_ -notmatch '^src/adagraph_nest/r07/v06_registry' }) {
    throw 'Solver source differs from the frozen campaign'
}
$before = git -C $analysis ls-remote --refs origin refs/heads/main refs/tags/public-v0.5 $publicBranch $publicTag
if ($LASTEXITCODE -ne 0 -or !($before -match "^$prior\srefs/tags/public-v0.5$")) { throw 'Prior checkpoint remote readback differs' }
$preserved = @($before | Where-Object { $_ -match '\srefs/(heads/main|tags/public-v0\.5)$' })
$public = Join-Path $root 'worktrees/public-v06'
if (!(Test-Path -LiteralPath $public)) { Invoke-Checked { git -C $analysis worktree add --detach $public $prior } }
$publicEvidence = Join-Path $public 'research/system-v06'
$releaseFiles = @('REPORT_VI.md','aggregate.json','SHA256SUMS.txt')
if (Test-Path -LiteralPath "$bundle/action-study.patch") { $releaseFiles += 'action-study.patch' }
if ($StudyCheckout -and 'action-study.patch' -notin $releaseFiles) { throw 'Study release bundle is missing its source patch' }
$pending = Join-Path $stage 'publication-v06-pending.json'
if (!(Test-Path -LiteralPath $pending)) {
    if ($before -match "\s($publicBranch|$publicTag)$") { throw 'Public refs already exist without a matching release receipt' }
    if ((git -C $public rev-parse HEAD) -ne $prior) { throw 'Unexpected public staging history' }
    Invoke-Checked { git -C $public restore --source=$head --staged --worktree -- src scripts tests pyproject.toml }
    Invoke-Checked { git -C $public diff --cached --exit-code $head -- src scripts tests pyproject.toml }
    if ('action-study.patch' -in $releaseFiles) { Invoke-Checked { git -C $public apply --check "$bundle/action-study.patch" } }
    $null = New-Item -Path $publicEvidence -ItemType Directory -Force
    foreach ($name in $releaseFiles) {
        Copy-Item -LiteralPath (Join-Path $bundle $name) -Destination (Join-Path $publicEvidence $name) -Force
    }
    Invoke-Checked { git -C $public add -- research/system-v06 }
    Invoke-Checked { git -C $public diff --cached --check }
    $paths = git -C $public diff --cached --name-only
    if ($paths | Where-Object { $_ -notmatch '^(src/adagraph_nest/r07/|scripts/r07/|tests/r07/|pyproject\.toml$|research/system-v06/(REPORT_VI\.md|aggregate\.json|SHA256SUMS\.txt|action-study\.patch)$)' }) {
        throw 'Staged publication includes a path outside the allowlist'
    }
    $secret = '(gh[pousr]_[a-z0-9]{20,}|github_pat_[a-z0-9_]{20,}|-+BEGIN (?:RSA |OPENSSH |EC |DSA |ENCRYPTED )?PRIVATE KEY-+|[A-Z]:[\\/](DuAn|Users)[\\/])'
    if (git -C $public diff --cached --unified=0 | Select-String -Pattern $secret -Quiet) { throw 'Staged publication requires manual secret review' }
    Invoke-Checked { git -C $public -c user.name=Irthn1311 -c user.email=167026378+Irthn1311@users.noreply.github.com `
        commit -m 'Publish AdaGraph-Nest v0.6 and full-dataset competitive evidence' }
    $receipt = @{commit = (git -C $public rev-parse HEAD); preserved_refs = $preserved; analysis_commit = $head}
    $receipt | ConvertTo-Json -Compress | Set-Content -Encoding Ascii -LiteralPath "$pending.tmp"
    Move-Item -LiteralPath "$pending.tmp" -Destination $pending
}
$receipt = Get-Content -LiteralPath $pending -Raw | ConvertFrom-Json
$sha = $receipt.commit
if ((git -C $public rev-parse HEAD) -ne $sha -or $receipt.analysis_commit -ne $head -or (git -C $public status --porcelain)) {
    throw 'Public staging no longer matches the release receipt'
}
$existing = @($before | Where-Object { $_ -match "\s($publicBranch|$publicTag)$" })
if ($existing.Count -eq 0) {
    Invoke-Checked { git -C $public push --atomic origin "${sha}:$publicBranch" "${sha}:$publicTag" }
} elseif ($existing.Count -ne 2 -or ($existing | Where-Object { $_ -notmatch "^$sha\s" })) {
    throw 'Remote v0.6 refs differ from the staged release receipt'
}
$tree = git -C $public rev-parse 'HEAD^{tree}'
$after = git -C $public ls-remote --refs origin refs/heads/main refs/tags/public-v0.5 $publicBranch $publicTag
foreach ($line in $receipt.preserved_refs) { if ($line -notin $after) { throw 'A preserved ref differs after push' } }
foreach ($ref in $publicBranch,$publicTag) { if (!($after -match "^$sha\s$ref$")) { throw "Readback failed for $ref" } }
$remoteTree = gh api "repos/Irthn1311/AdaGraph-Nest/git/commits/$sha" --jq .tree.sha
if ($LASTEXITCODE -ne 0 -or $remoteTree -ne $tree) { throw 'GitHub tree readback differs' }
foreach ($name in $releaseFiles) {
    $remote = gh api "repos/Irthn1311/AdaGraph-Nest/contents/research/system-v06/${name}?ref=$sha" | ConvertFrom-Json
    $expected = [Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $bundle $name)))
    if ($LASTEXITCODE -ne 0 -or ($remote.content -creplace '\s','') -cne $expected) {
        throw "Public evidence byte readback failed for $name"
    }
}
@{commit = $sha; tree = $tree; branch = $publicBranch; tag = $publicTag; verified_at = (Get-Date -Format o);
    evidence = $releaseFiles} | ConvertTo-Json -Compress | Set-Content -Encoding Ascii -LiteralPath "$stage/publication-v06.json"
"Remote readback verified $sha tree $tree"
