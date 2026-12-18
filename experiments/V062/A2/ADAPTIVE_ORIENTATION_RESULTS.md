# A2.4 adaptive orientation results

A2.4 adds independent angle and quota policies for PackingSolver. The selector proposes a search domain and quota. The coordinator owns the certified upper bound, admission of exact verified bytes, action budgets, and cleanup.

## Development evidence

- On the A1 30-second anytime factorial, cardinal-direct beat continuous-direct on 8 of 12 matched cases and tied on 4. Against geometry-discrete-direct it won 7 and tied 5. Geometry-discrete-direct versus continuous-direct was 3 wins, 6 ties, and 3 losses. These results support a cardinal-first default and a separate experiment for widening. [A1 matched contrasts](../../V061/A0-A1/EXPERIMENT_LEDGER/anytime-factorial30.json)
- The archived 120-second development phase was complete at 24/24 rows. Its 12 cardinal-direct rows reconciled with the archived independent `VALID` results and gain chains, deadline and cleanup evidence, and single physical P-slot topology. Cardinal-direct totaled 246 verified kits on this diagnostic cohort. The B1 hook binds the donor manifest and ledger SHA-256. [A1 120-second results](../../V061/A0-A1/EXPERIMENT_LEDGER/horizon120.json)
- The synthetic mixed kit has a 6060 × 40 mm rectangle and two 30 mm disks in a 6000 × 1500 mm sheet. At every cardinal angle, one sheet dimension must hold the full 6060 mm edge. The geometry-discrete menu supplies 11.204437°. The strict R0.7 reference verifier accepted one exact complete kit, with candidate SHA-256 `92183f4e65cd1ff184cd78c38c6c3758edceaf5ecdadbb62d4e35a1cb4928a81`. [Fixture generator](../../../scripts/r07/v062_orientation_fixture.py)

## Coordinator integration

Construct `PreparedAngles(solver.problem)` once for an adaptive invocation and reuse `prepared.select(target_misses=misses.get(target, 0), config=config)`. Use `OrientationConfig(angle_policy="adaptive")`. The one-shot `select_angles` gives the same decision. Cache scope is the pinned problem in one invocation. Construction stores the problem and computes geometry on demand. The exact span screen, orientation tuples and full-range sentinel are reused across attempts and verified gains. A serial test counted one geometry generator call for the blocked polygon across repeated requests and zero calls for the fitting polygon in that stage.

`AnglePlan.domains` follows `problem.pieces` order. For a polygon, encode a finite degree tuple as fixed `start=end` rotations with `mirror=false`. `None` uses the base `[0,360]` polygon interval. Preserve the native disk record. The blocked-span path widens only the blocked types in the geometry-discrete stage. A cardinal search miss on a cardinal-fit input can widen all polygon types. The next escalation uses full range. The pinned native engine still generates a finite candidate set from that interval. Exact span tests select a starting search domain and leave the certified bound to the caller. [Native angle semantics](../../V061/A0-A1/NATIVE_SOLVER_AUDIT.md)

The rotation tuples can be reused while `StudySolver._native_recipe` builds quota-sized instance JSON for each action. A dry call through the controller worktree's recipe, with backend launch omitted, produced the same direct-engine flags and exact copies `[k, 2k]` at targets 1 and 2. Only the polygon rotation field differed from the full-range baseline. At escalation the full-range recipe matched the base instance. Record `stage`, `reason`, `cardinal_blocked_types` and the pre-dispatch count. Scope misses to target at the current verified incumbent and clear them on verified gain. Check remaining wall time before dispatch after any lazy initialization. Under locked A1 scheduling, missed jumps may backfill before that same target widens. That behavior belongs in the angle-only contrast.

The quota helper supports `locked`, `linear`, `near-bound` and `jump-backfill`. Locked takes the existing A1 quota. Near-bound uses the adjacent quota within the configured gap and otherwise takes the A1 quota. Jump/backfill makes a bounded probe, then returns to the adjacent quota after a configured count of misses at the probe. Only the caller's certified upper bound constrains the quota. Use `select_target` independently of `select_angles` when changing one factor. The combined pure `select_attempt` applies angle history for the selected quota.

## Matched B1 hook

Run the manifest generator from the integrated checkout with `PYTHONPATH=src`. Supply the full SHA of that checkout and a new private output path. This command validates the archive and writes a manifest.

```powershell
python scripts/r07/v062_orientation_b1.py `
  --archive "$workspace/experiments/V061/A0-A1/private/horizon120" `
  --code-commit (git rev-parse HEAD) `
  --output "$workspace/experiments/V062/b1-angle.json"
```

The default plan pairs fresh A1 `cardinal-direct`, the V0.6.2 cardinal-direct control, and `b1-adaptive`. The fresh A1 arm checks the wrapper control against the locked A1 recipe. The adaptive contrast changes only `--angle-policy adaptive` relative to the wrapper control. Optional repeatable `--factor linear`, `--factor near-bound`, and `--factor jump-backfill` add separate target-only comparisons. The six-arm plan passed the R0.7 manifest parser against the live private archive. The donor contributes the same 12 development inputs, seed 106101, 120 seconds outer time, 118.75 seconds solver allocation, counterbalancing, verifier budget and memory limits. Run after the admission/reserve phase releases the shared host lock, using the controller's physical P-core profile and `--host-lock "$workspace/experiments/v06-benchmark.lock"`.

Read paired exact WA, verified kits, and startup-inclusive times to first and last strictly admitted gains. Check whether each widening stage was reached, where backfill was used, and whether timeouts, incomplete quotas, rejected certificates or cleanup failures account for a difference. Run the synthetic input through the pinned native direct path as a focused correctness check under the same lock discipline. Count any claimed native witness only after strict independent verification of the exact returned bytes. Keep the synthetic fixture outside the 12-case aggregate.

45 focused tests passed on the Windows reference interpreter. The A2 integrated B1 used outer 30 s, seed 206201 and the same 12 development cases. The 120 s manifest hook above remains available as a separate design.

| Arm | Verified runs | Kits | WA (m²) |
|---|---:|---:|---:|
| Locked A1 Cardinal-Direct | 12/12 | 206 | 36,015314 |
| A2 wrapper, cardinal + bound | 12/12 | 199 | 37,846883 |
| Adaptive angle | 12/12 | 202 | 37,262642 |
| Linear quota | 12/12 | 128 | 59,632379 |
| Near-bound | 12/12 | 204 | 36,898027 |
| Jump/backfill | 12/12 | 171 | 45,627221 |

Against the A2 wrapper control, near-bound won two, tied nine and lost one. It used the adjacent quota under its threshold on 12 dispatches. Adaptive angle won three, tied seven and lost two, with one geometry widening after a cardinal search miss. Linear and jump/backfill worsened total WA in this screen. Near-bound had the best within-wrapper contrast and was selected for B2. The locked A1 arm had lower total WA than all wrappers in this B1 tranche.

The pinned native Direct solver ran the noncardinal fixture at 12 s on one E-core. Cardinal returned a valid empty layout. The discrete geometry menu returned one kit after 0.794 s from invocation start, independently verified with WA 8.751945 m². This is a native correctness counterexample for the restricted angle domain.
