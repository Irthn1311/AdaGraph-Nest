# A2.5 stagnation repair results

## Archived A1 development traces

The audit checked the input, stdout, timeline and independent recheck file hashes for 72 terminal rows. It reconciled each commit chain against the final independent token and counted dispatches at exactly the last committed quota plus one, after the last commit. The pinned ladder omitted dispatch outcomes in its timeline. Its saved native receipts were matched by problem, supplied quota and invocation interval within a single dispatch.

| Archived phase | Repeated final next-quota misses | Median wall after last commit | Nonpositive Boolean face | Null certificate | Native cutoff | Verifier failures | Other adapter or solver failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 120 s Packing pair | 19/24 | 50.20 s | 322 | 66 | 21 | 6 | 0 |
| 300 s Packing pair | 22/24 | 223.01 s | 860 | 178 | 66 | 0 | 0 |
| 120 s pinned ladder | 9/12 | 18.39 s | 313 | 0 | 14 | 0 | 14 |
| 300 s pinned ladder | 11/12 | 165.63 s | 846 | 0 | 54 | 0 | 26 |

Repeated means at least two dispatches. The four phases reuse the same selected development cohort. The 2,341 nonpositive-face attempts come from one case at incumbent 5 and target 6. In each phase the failures used one native instance hash and a different backend seed per attempt. The paired cardinal-direct arm independently verified 9 kits at 120 seconds and 10 at 300 seconds on the same input. This supports switching away from a repeatedly failing recipe on that case. Null certificates, native cutoffs and verifier failures have separate dispositions and supply no strict infeasibility proof.

## Repair operator

`adagraph_nest.r07.v062_repair.run_repair(problem, *, target_k, deadline, seed, source=(), engine="D4", operator="frontier", diagnostic=None)` accepts a tuple of source poses. For D4/D5 it moves the rigid source toward an edge, constructs a capped candidate pool in full-span free strips plus blocker contacts, and calls the existing exact finite graph search with at most two released old positions. Angles include cardinal and common source angles. The strict graph rejects reconstructed sources it cannot certify. D6 ILS receives the rigidly shifted warm start and uses its existing strict proposal gate. The `baseline` operator calls the existing D4/D5 or D6 ILS on the same unshifted source.

A fragmented synthetic source has two radius-700 disks and no room for a third with both old centers fixed. The frontier operator independently verifies 3 kits with each of D4, D5 and D6. The synthetic source starts at exactly 2 verified kits.

The replay associates a source with its archived exact stdout and independent token, then reconstructs poses from the wire layout. Reconstruction and candidate geometry are charged to the worker budget. A complete candidate is sent to an isolated R0.7 verifier. A verified replay proposal is evidence about its exact new bytes and that replay budget. The historical incumbent remains the archived result. An unverified proposal, a later diagnostic check and a historical commit are three different evidence records.

## Snapshot-matched development ablation

The six arms (baseline/frontier for D4, D5 and D6) used two archived development layouts of 150 and 340 poses, including the repeated native failure case. Each received a fresh six-second outer cap and the same seed and source within its block. **0/12** attempts reached a verifiable next-kit proposal. The D4/D5 frontier generated 1.680 or 689 candidates, but its exact finite solver refused the reconstructed source as `reference_not_clean` in all four frontier attempts. The archived wire geometry remains independently verified under the R0.7 model. Strict search geometry and fitted wire verification are different predicates. Move/round-trip and clearance accounting must be reconciled before promoting this repair path. D6 remained able to search with its movable source but delivered no complete proposal in either paired block.

The strict-seed follow-up allowed removal of at most two existing poses, charged to the original removal budget. A verified near-1 mm disk fixture reached the next quota with this repair. On three archived layouts conditioned at 12 s, all 12 matched attempts still produced no proposal. The six trim arms stopped at the trim limit. Recovered ledger rows from before the user pause were checked against their original action and Job receipts and counted once.

## Reproduction

From the lane checkout, use the campaign reference Python with the checkout's `src` on `PYTHONPATH`. Use fresh output paths. The replay validates the selected E-core against the host inventory and takes the shared host lock.

```powershell
$env:PYTHONPATH = "$PWD/src"
$py = "../../environments/python-reference/.venv/Scripts/python.exe"
$archive = "../../experiments/V061/A0-A1/private"
$lock = "../../experiments/v06-benchmark.lock"
$out = "../../experiments/V062/lane-repair-private"
& $py scripts/r07/v062_repair_audit.py --archive $archive --output "$out/trace-audit-final.json"
& $py scripts/r07/v062_repair_replay.py --mode repair --archive $archive --run 12 --run 9 --seconds 6 --output "$out/repair-action" --affinity 0x80000 --host-lock $lock
```

The private output includes per-arm source hashes, worker and verifier Job receipts, phase timing, and any staged proposal and matching verification token. No holdout was accessed.
