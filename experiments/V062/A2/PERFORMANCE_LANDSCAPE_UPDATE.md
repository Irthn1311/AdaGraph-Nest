# Performance landscape update

A0–A1 established a development anchor at fresh 120 s on 12 exposed cases. Cardinal direct reached 246 kits and 24.672231 m² WA, compared with 214 kits and 35.366982 m² for frozen v0.6 Packing and 217 kits and 34.174606 m² for the v0.5 quota ladder. The ladder used the same deadline and physical masks in a separate tranche. Treat its cross-tranche timings as descriptive. [A0–A1 report](../../V061/A0-A1/REPORT_VI.md)

B1 tests verifier admission placement using matched Packing recipes at the same outer budget and physical slot. B2 tests the selected v0.6.2 challenger against all three historical recipes in one fresh 120 s cohort. The initial cohort has 24 cases, with 16 new to the indexed A1 solver runs and 8 repeats. It spans all ten frozen area/complexity strata and uses seed 206211. Prior V06 screen exposure is possible. Report paired exact WA endpoint deltas and kit wins, ties and losses for each phase, plus strata, A1 exposure and selection roles. [Cohort registry](CASE_REGISTRY.json)

## Windows commands

Set `$w` to the workspace root and `$runner` to the clean integrated checkout. Run these commands from that checkout.

```powershell
$py = Join-Path $w 'environments/python-reference/.venv/Scripts/python.exe'
$env:PYTHONPATH = Join-Path $runner 'src'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:RAYON_NUM_THREADS = '1'
$private = Join-Path $w 'experiments/V062/A2/private'
& $py scripts/r07/v062_campaign.py freeze-cohort --workspace $w --output "$private/b2-cohort-team.json"
powershell -File scripts/r07/run_v062_comparison.ps1 -Workspace $w -Runner $runner -Slots 6
```

The launch script picks the largest verified within-phase total WA improvement from B1. If all qualified factors lose, it carries the byte-identical cache arm as an engineering control. It keeps the selected factor and cache composition separate when both are eligible. `freeze-b2` records the physical P masks and available memory under the shared benchmark lock. The input manifest uses official filenames and harness-generated digest provenance.

One seed and four or five arms produce 96 or 120 runs. The matched throughput profile provides one logical CPU per physical P-core and keeps all arms in each case/seed block on the same mask. Concurrency can decline when RAM is limited. The short serial replay tests timing separately.

```powershell
& $py scripts/r07/v062_evidence.py reconcile-a1 --workspace $w --historical-bks
& $py scripts/r07/v062_evidence.py aggregate --workspace $w --b1 "$private/b1-paired-admission" --b2 "$private/b2-team" --output "$private/evidence-b1-b2"
```

Pass either phase by itself when it closes first. The evidence command audits matched coverage, exact result receipts and retry selection, preserves source ledgers, and scores from the independent final token. `grouped-aggregate.json` has a publication-safe field list. The private `bks-overlay-private.json` retains the witness paths, digests and tier provenance. A source budget over 120 s never enters the fresh-120 tier. Ties retain the previous historical witness. These are verified observed BKS values under R0.7.

B2 closed at 120/120 terminal runs with 119 independently valid outputs. Locked Cardinal-Direct recorded 482 kits and 45.819171 m² WA. Near-bound recorded 481 kits and 46.023524 m², and its cache combination recorded 480 kits and 46.235608 m². The 16-case group new to A1 tied the near-bound and Cardinal-Direct totals. Evidence remains official development with one seed. [Paired ablation](INTEGRATION_ABLATION.md)
