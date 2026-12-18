# V0.6.2 execution architecture audit

A2.0 and A2.1a profiled the unchanged R0.7 package at `a43d901`. The reference verifier is `agn.r07.verifier.v2` under `r07-fitted-solid-epsilon-v1`. The archive reader admits completed A1 development ledgers only. Live runs use either the exact independently rechecked development bytes or small synthetic fixtures. Each measurement below belongs to its stated workload and clock.

## Execution and admission

1. The coordinator pins and parses the problem, derives a certified upper bound, and issues a timed action lease. A Windows Job runs the engine worker. For nested v0.6 Packing, the worker builds a native instance and starts the pinned executable in a child Job.
2. Packing reads native certificates, converts a complete exact-quota candidate to R0.7 bytes, and runs a worker verifier. A passing token binds the problem digest, byte digest, model and exact kit count. The worker writes a framed proposal for the parent.
3. The parent checks the frame and runs its isolated verifier before committing. The exact committed bytes are eligible for output. The campaign harness runs a separate final recheck after collecting stdout, with its own budget and receipt. That final recheck is outside the solver wall figures below.
4. The runner records launch-to-return wall time, tree CPU and the native Job commit high-water mark. Cutoff reserves time for termination and drain. Cleanup confirmation and finish time are both required for deadline success. A receipt lacks a time series for individual child exits.

The production D6 worker is Python and uses a float layout/proxy loop and a strict candidate gate. D4 builds a pool and checks its blocker graph before bounded repair; D5 shares pool/graph construction and has its own fixed-pool selection. Their window, pose and cap choices govern actual search exposure.

## A1 archived development measurements

Seven completed A1 phases contained 276 terminal rows across fixed-target and anytime designs. These are historical performance-core receipts. Shown values are median / nearest-rank p95 / max. A sample of 12 or fewer has p95 equal to max. Native rows count action invocations, including terminated actions where present. The solver tree includes children. CPU seconds from nested Jobs can overlap and must not be added to their outer Job's CPU.

| Recorded phase and arm | Solver rows | Solver Job wall (s) | Solver sampled peak RSS (MiB) | Solver peak commit (MiB) | External verifier Job wall (s) | Native Jobs | Native Job wall (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed 12 s, cardinal-direct | 10 | 4.08 / 4.90 / 4.90 | 74 / 78 / 78 | 48 / 52 / 52 | 3.21 / 4.02 / 4.02 | 10 | 0.38 / 0.55 / 0.55 |
| Fixed 12 s, cardinal-tree | 10 | 8.32 / 10.42 / 10.42 | 316 / 482 / 482 | 320 / 478 / 478 | 1.74 / 3.50 / 3.50 | 10 | 4.81 / 8.94 / 8.94 |
| Anytime 30 s ablation, cardinal-direct | 12 | 28.37 / 28.50 / 28.50 | 92 / 102 / 102 | 65 / 76 / 76 | 5.53 / 6.52 / 6.52 | 73 | 0.57 / 6.71 / 6.74 |
| Anytime 30 s ablation, frozen bound-cardinal | 12 | 28.41 / 28.50 / 28.50 | 222 / 236 / 236 | 226 / 292 / 292 | 4.88 / 5.96 / 5.96 | 134 | 0.98 / 1.93 / 6.62 |
| Anytime 120 s, cardinal-direct | 12 | 117.76 / 118.37 / 118.37 | 93 / 110 / 110 | 67 / 82 / 82 | 5.54 / 7.19 / 7.19 | 168 | 2.51 / 20.44 / 20.81 |
| Anytime 120 s, frozen bound-cardinal | 12 | 117.85 / 118.50 / 118.50 | 224 / 264 / 264 | 239 / 270 / 270 | 6.51 / 6.90 / 6.90 | 543 | 0.34 / 6.81 / 20.85 |
| Anytime 120 s, v0.5 quota ladder | 12 | 117.69 / 118.41 / 118.41 | 96 / 108 / 108 | 70 / 83 / 83 | 6.19 / 7.33 / 7.33 | 555 | 0.31 / 2.83 / 25.64 |

The fixed 12 s cardinal-direct native Jobs used 0.352 / 0.469 / 0.469 CPU seconds and 10.2 / 12.7 / 12.7 MiB peak commit. Cardinal-tree used 4.508 / 8.703 / 8.703 CPU seconds and 304 / 462 / 462 MiB peak commit. Fixed-target tree also produced valid empty layouts; a lower external recheck median reflects a different output workload. The 120 s cardinal-direct and frozen bound-cardinal arms had respectively 12,951–26,520 and 7,195–22,440 vertices in their final candidates. In that scope 32 frozen-bound native invocations timed out, with 0 for cardinal-direct. Native wall includes launch, search and process return. The archived receipts cannot split native search from all of its setup and output work. Native RSS sampling is generally absent in these historical receipts; the table's RSS column is the outer solver tree.

Earlier A0.3 finalist diagnostics observed 120 worker-and-coordinator verification pairs at 4.546 s median and 5.292 s p95 combined, alongside 124 worker verifier cutoffs. That cohort used a different design and topology. It motivates testing one parent admission check, with the controlled B1 estimate reserved for the actual nested cardinal-direct pair.

## Live verifier replay of unchanged development bytes

In each 120 s arm, the replay took the largest admitted positive output per case by kit count, then chose the low, middle and high placed-vertex ranks. It ran the ordinary isolated verifier and its opt-in instrumented path once each, alternating their order. All 12 tokens equaled the archived independently checked token (model, verifier version, verdict, score, problem digest and candidate digest). Serial E affinity was `0x80000`, each Job had a 768 MiB commit limit and a 20 s cap, and the host lock was held. This small, purposeful sample measures phase attribution. It has no population percentile interpretation or matched arm-performance claim.

| Source arm, size rank | Placements | Placed vertices | Max vertices per outline | Output KiB | Gap-oracle calls | Profile Job wall (s) | Exact narrowphase (s) | Sweep only (s) | Sampled peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Cardinal-direct, low | 270 | 12,951 | 89 | 491 | 483 | 6.25 | 4.50 | 0.081 | 38.0 |
| Cardinal-direct, middle | 560 | 21,336 | 89 | 821 | 1,020 | 10.09 | 7.81 | 0.172 | 43.4 |
| Cardinal-direct, high | 728 | 26,520 | 81 | 1,023 | 1,179 | 10.90 | 7.71 | 0.253 | 46.9 |
| Frozen bound-cardinal, low | 150 | 7,195 | 89 | 279 | 251 | 4.29 | 3.21 | 0.050 | 35.1 |
| Frozen bound-cardinal, middle | 351 | 18,135 | 89 | 699 | 632 | 10.64 | 8.17 | 0.131 | 43.3 |
| Frozen bound-cardinal, high | 616 | 22,440 | 81 | 874 | 1,011 | 12.56 | 9.57 | 0.254 | 45.7 |

Each selected layout is polygon-only. There are 15–26 concave pieces per kit by quantity. The verifier checked one sheet wall condition per placement. Shapes are fitted using rational covariances and conservative square-root enclosures before an x-sorted, expanded-box sweep. A yielded polygon pair runs containment and an edge-box nested loop, with intersection and exact segment distances for surviving edge pairs. Headroom depends on both outline complexity and packing arrangement. The middle cardinal-direct layout spent slightly more time in the exact pair oracle than the high layout despite fewer candidates.

| Live replay metric (six observations per reported mode) | Median | P95 | Max |
|---|---:|---:|---:|
| Instrumented Job wall (s) | 10.368 | 12.557 | 12.557 |
| Instrumented Job CPU (s) | 9.063 | 10.188 | 10.188 |
| Reference verifier inside instrumented process (s) | 10.022 | 12.198 | 12.198 |
| Fit and wall (s) | 1.515 | 1.990 | 1.990 |
| Narrowphase (s) | 7.762 | 9.575 | 9.575 |
| Sweep excluding narrowphase (s) | 0.151 | 0.254 | 0.254 |
| Job wall less measured child phases (s) | 0.344 | 0.448 | 0.448 |
| Instrumented sampled peak RSS (MiB) | 43.33 | 46.94 | 46.94 |
| Instrumented peak Job commit (MiB) | 31.29 | 33.84 | 33.84 |
| Ordinary Job wall (s) | 11.293 | 12.147 | 12.147 |
| Ordinary sampled peak RSS (MiB) | 43.23 | 47.21 | 47.21 |

Narrowphase used 74–82% of reference verifier time in these six layouts; sweep excluding it used 1.3–2.5%. The narrowphase counter includes edge boxes, containment, intersections and distances. It cannot attribute a percentage to a particular inner predicate. The Job remainder includes interpreter imports, host and Job operations, uninstrumented code, and scheduling. Timing differences between the instrumented and ordinary single replays vary by direction on the same bytes, so those observations cannot estimate instrumentation cost.

## Windows constraints

The current runner uses Windows Job limits for aggregate committed virtual memory. The sampled RSS is a sum of process working sets at roughly 100 ms intervals. Short-lived peaks may fall between samples, and shared resident pages can appear in more than one working set. A nested Job can have an effective ceiling imposed by its enclosing Job. Adding parent and child peaks would also count overlapping members twice. [Runner accounting documentation](../../../src/adagraph_nest/r07/runner.py) and [Microsoft Job Object memory accounting](https://learn.microsoft.com/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information).

Windows can terminate ordinary descendants through the Job hierarchy. Launch, timeout, cancellation request and confirmed drain require separate evidence. An in-process C ABI shares the caller's address space and limits; moving a call inside the coordinator also moves its native failure and allocation behavior into that process. A DLL-backed worker can keep the current process boundary and use a per-action job, or a persistent verifier Job can amortize startup if its restart and per-request deadline semantics are verified. [Windows Job Objects](https://learn.microsoft.com/windows/win32/procthread/job-objects), [nested Jobs](https://learn.microsoft.com/windows/win32/procthread/nested-jobs), and [CPython ctypes](https://docs.python.org/3.13/library/ctypes.html).

## Reproduction

From the lane checkout, use the reference Python environment and set `PYTHONPATH` to `src`. Put replay and live profiler outputs in fresh private directories outside the checkout. The archive command can take multiple `--phase` arguments; it never starts a worker.

```powershell
$env:PYTHONPATH = Join-Path $PWD 'src'
$py = '../../environments/python-reference/.venv/Scripts/python.exe'
$phase = '../../experiments/V061/A0-A1/private/horizon120'
$lock = '../../experiments/v06-benchmark.lock'
& $py scripts/r07/v062_profile.py archive --phase $phase --output ../../experiments/V062/archive-new.json
& $py scripts/r07/v062_profile.py replay --phase $phase --arm cardinal-direct --arm v06-frozen-bound-cardinal --host-lock $lock --output ../../experiments/V062/replay-new
& $py scripts/r07/v062_profile_live.py --backend-path $pinnedPackingExe --host-lock $lock --output ../../experiments/V062/live-new
```
