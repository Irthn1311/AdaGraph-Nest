# Performance landscape update

A0–A1 established a development anchor at fresh 120 s on 12 exposed cases. Cardinal direct reached 246 kits and 24.672231 m² WA, compared with 214 kits and 35.366982 m² for frozen v0.6 Packing and 217 kits and 34.174606 m² for the v0.5 quota ladder. The ladder used the same deadline and physical masks in a separate tranche. Treat its cross-tranche timings as descriptive. [A0–A1 report](../../V061/A0-A1/REPORT_VI.md)

B1 tests verifier admission placement using matched Packing recipes at the same outer budget and physical slot. B2 tests the selected v0.6.2 challenger against all three historical recipes in one fresh 120 s cohort. The initial cohort has 24 cases, with 16 new to the indexed A1 solver runs and 8 repeats. It spans all ten frozen area/complexity strata and uses seed 106101. Prior V06 screen exposure is possible; the panel is official development. Report paired exact WA endpoint deltas and kit wins, ties and losses for each phase, plus strata, A1 exposure and selection roles. [Cohort registry](CASE_REGISTRY.json)

## Windows commands

Set `$w` to the workspace root and `$runner` to the clean integrated checkout. Run these commands from that checkout.

```powershell
$py = Join-Path $w 'environments/python-reference/.venv/Scripts/python.exe'
$env:PYTHONPATH = Join-Path $runner 'src'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:RAYON_NUM_THREADS = '1'
$private = Join-Path $w 'experiments/V062/private'
$commit = git -C $runner rev-parse HEAD
& $py scripts/r07/v062_campaign.py freeze-cohort --workspace $w --output "$private/b2-cohort.json"
& $py scripts/r07/v062_campaign.py freeze-b2 --workspace $w --cohort "$private/b2-cohort.json" --output "$private/b2.json" --slots 4 --code-commit $commit --challenger reserve-shape=shape
```

Use `--challenger angle-adaptive=shape,adaptive` for the orientation candidate if shape reserve carries forward. Use `a1,adaptive` if A1 reserve carries forward. For a separately preregistered seed tranche, pass `--seed` for each fixed seed and use new manifest and result paths. `freeze-b2` acquires the shared workspace lock and records the selected physical P masks and the available-memory snapshot. It requires the reference Python executable used by the source recipes.

After controller clearance, match the worker and slot count to the freeze and pass the same workspace lock to R0.

```powershell
& $py -u -m adagraph_nest.r07.v06_parallel "$private/b2.json" "$private/b2" --profile throughput --workers 4 --slots 4 --core-class performance --host-lock "$w/experiments/v06-benchmark.lock"
```

One seed and four arms produce 96 runs. Four occupied slots give about 48 minutes at the full outer solve budget and about 57 minutes 36 seconds with every 24-second independent recheck fully used, before staging overhead. Three slots give 64 minutes and 76 minutes 48 seconds respectively. Actual duration depends on early exits, recheck time, available RAM and retries.

```powershell
& $py scripts/r07/v062_evidence.py reconcile-a1 --workspace $w --historical-bks
$b2Pin = (Get-FileHash "$private/b2.json" -Algorithm SHA256).Hash.ToLowerInvariant()
& $py scripts/r07/v062_evidence.py aggregate --workspace $w --b1 "$w/experiments/V062/A2/private/b1-paired-admission" --b2 "$private/b2" --b2-manifest-sha256 $b2Pin --output "$private/evidence-b1-b2"
```

Pass either phase by itself when it closes first. The evidence command audits matched coverage, exact result receipts and retry selection, preserves source ledgers, and scores from the independent final token. `grouped-aggregate.json` has a publication-safe field list. The private `bks-overlay-private.json` retains the witness paths, digests and tier provenance. A source budget over 120 s never enters the fresh-120 tier. Ties retain the previous historical witness. These are verified observed BKS values under R0.7.

B2 performance remains unmeasured at the cohort freeze.
