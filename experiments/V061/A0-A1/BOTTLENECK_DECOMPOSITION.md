# A0.3 Bottleneck decomposition

The four failed official 120-second checkpoint runs stopped because the solver could not confirm cleanup of an inner action by its action deadline. All four had already committed valid incumbents, and the outer harness confirmed cleanup within its own deadline. The solver returned exit code 2, so the harness skipped independent final verification and retained all four failure outcomes.

The development cohort exposes a separate bottleneck. The Packing worker verifier reached its cutoff in 124 of 244 calls (50.8%), with cleanup confirmed in all 124. Of the six distinct archived layouts selected for verifier-only replay, all six independently verified at their exact targets. Those same problem and candidate bytes account for 12 of the 124 timeouts. The other 112 have no geometry verdict from this audit.

## Official 120-second checkpoint

Reconciled the terminal and attempt JSONL exports to copied SQLite checkpoints. The paused baseline phase had 94 valid and two failed rows of 96 recorded. The paused challenger phase had 62 valid and two failed rows of 64 recorded. Each failure was on its first attempt. Both phases originally planned 2,000 rows. The development cohort below is separate.

| Phase and run | Arm | Terminal action and target | Last internal commit | Outer wall / spare to cap (s) | Disposition |
|---|---|---|---:|---:|---|
| Baselines 7 | v05-certified-d6 | 19, D6 at 9 | 8 | 106.646 / 13.354 | Cleanup |
| Baselines 69 | v05-certified-d6 | 16, D6 at 11 | 10 | 85.809 / 34.191 | Cleanup |
| Challengers 56 | dual-switch-online | 17, Packing at 9 | 8 | 57.644 / 62.356 | Cleanup |
| Challengers 60 | dual-switch-online | 32, D6 at 14 | 13 | 111.928 / 8.072 | Cleanup |

| Phase and run | Outer start to first selection (s) | Outer start to last internal commit (s) | Sum of worker invocation wall (s) | Terminal worker wall (s) | Terminal worker cutoff to return (s) | Coordinator stop to final event (s) |
|---|---:|---:|---:|---:|---:|---:|
| Baselines 7 | 0.346 | 32.274 | 97.029 | 7.400 | 0.251 | 2.957 |
| Baselines 69 | 0.300 | 25.633 | 76.355 | 7.400 | 0.250 | 2.951 |
| Challengers 56 | 0.311 | 21.709 | 49.743 | 4.757 | 0.252 | 0.751 |
| Challengers 60 | 0.347 | 30.987 | 98.832 | 4.755 | 0.251 | 0.751 |

Each terminal worker recorded a termination request, an unconfirmed Job drain, and an empty proposal stream. The four outer processes returned 0.019–0.027 seconds after their final events. The Job receipts show the missed inner drain deadline but lack timestamps for individual child exits and resource release. Worker wall includes startup, computation and cleanup. The columns mix intervals and cumulative observations, so they do not add up to outer wall.

The emitted stdout hashes match the last committed proposal headers and the corresponding internal VALID tokens. Isolated R0.7 replay of all four stdout snapshots returned exact VALID counts of 8, 10, 8 and 13. The interrupted Packing action in challenger run 56 also left a staged 9-kit candidate with an empty verifier token and no completed worker verifier invocation receipt. Its exact bytes independently verified at 9 kits after the run. The 8-kit incumbent and the 9-kit candidate are distinct artifacts. The later check cannot establish when the 9-kit verifier would have completed under the original action budget. None of these posthoc results changes the original admitted score.

## Packing development finalist cohort

Reconciled 64 terminal runs (62 valid, two nonzero exits). There were 371 Packing dispatches across the four Dual arms. A total of 370 produced worker result receipts. The missing receipt corresponds to one dispatch with unconfirmed worker cleanup. Of the 370 receipts, 364 included a native invocation.

| Worker result or evidence | Count | Classification |
|---|---:|---|
| Verified at worker, with another verifier invocation at coordinator | 120 | Exact quota confirmed at worker |
| Certificate rejected before verification | 102 | Archived certificate bytes decode to JSON null in all 102. No candidate was available to convert. The adapter logged a generic exception. |
| Backend timed out and no certificate archived | 18 | No certificate available for diagnosis |
| Action timed out before native invocation | 6 | No native launch after reserve |
| Worker verifier timed out and job cleanup confirmed | 124 | Verification cutoff. See exact-byte results below. |
| Dispatch with no returned worker receipt | 1 | Unconfirmed inner cleanup, outside the 370 receipts |

No archived certificate in this receipt set demonstrated a malformed non-null candidate or a quota-count rejection. No completed worker token signaled invalid geometry, and none of the six independently replayed timeout layouts failed geometry. The unadjudicated bytes cannot be assigned a schema, quota, or geometry outcome. In particular, an absent certificate cannot distinguish unfinished search from inability to find a feasible layout within the native slice.

| Historical wall interval (s) | N | Median | P95 |
|---|---:|---:|---:|
| Action selection to native invocation start | 364 | 0.239 | 0.284 |
| Adapter receipt start to native invocation start | 364 | 0.002 | 0.003 |
| Native invocation start to return | 364 | 0.805 | 3.297 |
| Native return to worker verifier invocation start | 244 | 0.105 | 0.140 |
| Worker verifier invocation, all | 244 | 2.787 | 3.039 |
| Worker verifier invocation, exited normally | 120 | 2.253 | 2.874 |
| Worker verifier invocation, timed out | 124 | 2.932 | 3.052 |
| Worker verifier start to execution cutoff, timed out | 124 | 2.896 | 3.020 |
| Worker verifier cutoff to job return, timed out | 124 | 0.033 | 0.050 |
| Coordinator verifier invocation | 120 | 2.283 | 2.422 |
| Sum of the two verifier invocations within the same action | 120 | 4.546 | 5.292 |

P95 uses nearest rank. The selection interval contains the adapter staging interval, and invocation totals include startup and cleanup. Sample coverage differs by phase. Native receipt wall is process occupancy and has no internal search breakdown. Native return to worker verification also includes certificate readback, conversion and candidate staging, whose individual historical timings are unavailable. The paired verifier total is directly observed on matched actions. It does not estimate the speedup, deadline compliance, or WA of a different admission path.

### Exact-byte replay after cutoff

The 124 worker timeouts all preserved candidate bytes. Two timed-out invocations left matching VALID tokens for the same 14-kit layout, and the other 122 left empty tokens. A token left by a timed-out process establishes a valid layout when bound to the exact bytes and problem. It does not establish that the coordinator could have admitted it before cutoff, since token publication time was not logged.

The diagnostics replayed one archived-token control and five tokenless layouts selected by ordered target and cutoff budget across distinct problem and candidate hashes. The five tokenless targets were 8, 12, 14, 16 and 18. Both the control and all five tokenless layouts verified at exact quota. Across the timeout ledger these six distinct layouts match 12 actions, including the two with archived tokens. Across all 124 timed-out actions there are 55 distinct problem and candidate pairs. This purposeful sample cannot estimate the valid fraction of the remaining 49 pairs.

For the six timeout replays, the verifier Job median was 4.822 s, with a median 4.525 s inside the reference verifier, 0.008 s parsing the input, 0.017 s reading the candidate, and under 0.001 s writing the token. The median per-replay remainder was 0.280 s, which includes interpreter startup, runner and Job overhead, and uninstrumented work. These were serial diagnostics on a Windows E-core with a 20-second per-invocation cap and a 768 MiB Job limit. The differing topology and contention preclude historical wall comparisons. Across the four incumbents, the interrupted candidate and the six timeout replays, all 11 diagnostic Jobs exited normally and confirmed cleanup.

## Reproduction

Use the repository source on PYTHONPATH and run the script from the repository root. Supply the archived V06 stage and a fresh private output path outside it. The offline audit verifies timeline hashes, checks each inspected certificate against its recorded hash, reconciles copied SQLite and the JSONL views, and writes a separate private JSON summary. The two checkpoint failure populations and the finalist development phase are pinned by their ledger hashes in that summary.

```powershell
$env:PYTHONPATH = "$PWD/src"
$v061Stage = Resolve-Path ../../experiments/V06
python scripts/r07/v061_bottleneck.py --stage $v061Stage --output ../../experiments/V061/A0-A1/my-audit
```

The optional argument `--diagnostic-affinity-mask 0x80000` enables the serial verifier-only checks on the recorded E-core. It writes source and candidate hashes, invocation receipts, tokens and phase timings under the new output directory. The private diagnostic bundle from this audit is under `experiments/V061/A0-A1/bottleneck-diagnostic` in the campaign workspace. No solver, native backend or performance run was started for this analysis.
