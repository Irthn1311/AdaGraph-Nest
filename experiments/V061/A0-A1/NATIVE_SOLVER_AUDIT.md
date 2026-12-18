# A1.1 pinned PackingSolver native audit

## A1.2 eligibility

The pinned Windows executable supports tree search and direct-trigonometry local search as separately selectable proposal engines. The polygon angle domain is a separate input parameter. Both engines produced independently valid R0.7 layouts with cardinal rotations and with a full-range input that required a noncardinal rotation. Use explicit engine flags and per-polygon JSON domains for a controlled comparison. Include the automatic portfolio as its own recipe if required.

The existing `v06_packing` profiles change both factors together. `orthogonal` uses cardinal JSON and enables tree search. `auto` uses full-range JSON and defers engine selection to the backend. A1.2 uses a separate angle-domain factor, with the same single-sheet, exact-quota instance, gap, limits, seed policy and independent verifier across arms. [Current wrapper](../../../src/adagraph_nest/r07/v06_packing.py)

## Pin and build

- Upstream commit `43062ab1acda30b605fb406e0318a6a2eee1dbb0`. The cached source ZIP embeds that commit. Its SHA-256 is `62e0101cc5c12040852c56f80447dc602246e7b3abc2418adecf744c9ea0b6a7`. The 31 audited source files matched the Git blob IDs in the cached recursive upstream tree at the same commit. The existing cache supplied the exact source, so no fresh fetch or build was needed. [Pinned upstream tree](https://github.com/fontanf/packingsolver/tree/43062ab1acda30b605fb406e0318a6a2eee1dbb0)
- `packingsolver_irregular.exe` SHA-256 `1d587164dc6c10d5e673da7c1c261eb24b26952d4e96c7f705a933efa0409014`. The executable on disk and the corresponding member of the pinned Windows x64 release ZIP matched. The ZIP SHA-256 is `480929121b803a8e1b5f5155c6a96bf6f50cc9db0553d75c03347d6b94edb09e`. The executable stayed in place.
- The release builds in Release mode with the default solver options and tests off. CLP and HiGHS default on. Knitro and SCIP default off. Direct PE imports list only `KERNEL32.dll`. This describes the executable's import table. The native probes separately establish which optional solver paths run. Build dependencies include Boost.Program_options, Shape, OptimizationTools, TreeSearchSolver, LocalSearchSolver and MathOptSolversCMake. [Release workflow](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/.github/workflows/release.yml) · [Build options](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/CMakeLists.txt) · [Dependency pins](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/extern/CMakeLists.txt)

## CLI contract

The executable registers `-h`, which prints the option list and exits 1. `--help` exits 1 with an unrecognized-option error. Search toggles take explicit Boolean values. The primary A1.2 recipes are:

| Recipe | Native engine arguments |
| --- | --- |
| Tree search only | `--use-tree-search true --use-local-search-direct-trigonometry false` |
| Direct-trigonometry local search only | `--use-tree-search false --use-local-search-direct-trigonometry true` |
| Both explicitly selected | `--use-tree-search true --use-local-search-direct-trigonometry true` |
| Native automatic selection | Omit engine arguments. Both flags set to `false` also enter automatic selection when no other eligible engine is enabled. |

These selections describe the scheduled engines for the single-bin `feasibility` objective. Shared item-fit checks, preprocessing, bounds and trivial shortcuts can run before the selected engines. The pinned feasibility branch disables periodic packing before dispatch. Its default may schedule tree search, column generation and direct trigonometry together, or favor sequential value correction at high copy counts. A request for maximal spaces alone also leaves automatic dispatch eligible in this branch. Windows Job Object affinity determines the resources available to the participating threads. [CLI parsing](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/src/irregular/main.cpp#L63-L151) · [Feasibility dispatch](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/src/irregular/optimize.cpp#L1384-L1413)

| Other switches exposed by this build | Scope and disposition |
| --- | --- |
| `--use-tree-search-periodic-packing`, `--use-tree-search-maximal-spaces` | Separate kernels. Maximal spaces is single-bin. These were read in source and are outside the isolated A1.2 pair. |
| `--use-local-search-linear-programming`, `--linear-programming-solver` | Separate heuristic. The simple probe accepted `highs` and yielded an `LS-LP` witness. The top-level selector is passed to shared 1D preprocessing and other subsolves. The local-search wrapper does not forward it as a per-LS solver selector. |
| `--use-local-search-nonlinear-programming`, `--use-local-search-black-box-optimization` | Separate local-search modes with Knitro-dependent optimization paths. An all-polygon NLP fixture reached that path and reported `Knitro not available`. BBO returned `LS-BBO it 0` on both fixtures. The black-box separator source requires Knitro if its optimization step is reached. Exclude both as dependable A1.2 engines. |
| `--use-tree-search-relative-positions`, `--use-global-nonlinear-programming` | Distinct proof-oriented algorithms. See proof scope below. |
| `--use-milp-raster` | A separate raster model for single-bin feasibility or knapsack in this dispatch. No continuous R0.7 proof or A1.2 eligibility was established. |
| `--use-sequential-value-correction`, `--use-dichotomic-search`, `--use-column-generation`, `--use-benders-decomposition` | Other objective/portfolio paths. The single-bin feasibility dispatch disables them. |

Use `--input`, `--certificate`, `--output`, `--time-limit`, `--seed` and `--optimization-mode anytime` for the probe recipe. The option `--reduce false` kept the fixtures on the original model before dispatch. Freeze the same preprocessing setting for matched runs. The native `--memory-limit` is expressed in MiB. The fixture runner applies the Windows Job Object memory and wall limits independently. Set wall spacing through JSON `bin_types[].item_bin_minimum_spacing`. The pinned CLI registers `--item-bin-minimum-spacing` but does not apply the value in its input-override code. There is no movable incumbent import in this CLI. JSON `fixed_items` locks individual poses and consumes quota. [Input overrides](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/src/irregular/main.cpp#L163-L200) · [Fixed-item parser](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/src/irregular/instance_builder.cpp#L708-L726)

## Rotation domains

All angles are degrees. Encode the cardinal domain as four `allowed_rotations` objects with `start=end` at 0, 90, 180 and 270 and `mirror:false`. Encode the full-range domain as a single `{"start":0,"end":360,"mirror":false}` object. An arbitrary fixed angle such as 10° is also accepted. With an empty list, the builder defaults to fixed 0° without reflection. Leave `--continuous-rotations` absent for a JSON-controlled comparison. Its presence replaces the allowed rotations of **all** item types with `[0,360]` and disables reflection.

Tree search and direct trigonometry both call `compute_item_type_rotations`. It derives a finite, filtered list from interval endpoints, edge and hull alignments, bin-fit critical angles and the generator's budgets. The direct-trigonometry separator then uses orientation IDs and position moves. Full-range input lets either engine try noncardinal orientations. It supplies no exhaustive search of the continuous angle domain. Use unambiguous profile names such as `tree_cardinal`, `tree_full_range`, `trig_cardinal` and `trig_full_range`. [Rotation input](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/src/irregular/instance_builder.cpp#L792-L811) · [Candidate generator](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/src/irregular/rotations.cpp) · [Direct-trigonometry orientations](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/src/irregular/direct_trigonometry/separator.cpp#L405-L496)

## Native capability fixtures

The synthetic input uses a 6000 × 1500 mm sheet, a translated rectangle, and a 30 mm radius disk. The bar is either 520 × 40 mm or 6060 × 40 mm. The longer bar exceeds both sheet dimensions at every cardinal orientation. The exact-quota adapter imports pose transforms for the original geometry and an isolated R0.7 verifier checks the serialized bytes. The native instance used 1.001 mm item spacing to retain a small search margin over the R0.7 requirement. This was functionality testing with seed 17 and a 0.45 s native cap, serial on E-core 19 (mask `0x80000`).

| Probe | Native evidence | Independent R0.7 outcome |
| --- | --- | --- |
| Tree search, cardinal short bar | `TS`, 0° | VALID, one kit |
| Direct trigonometry, cardinal short bar | `LS-DT`, 90° | VALID, one kit |
| Tree search, fixed 10° long bar | `TS`, 10° | VALID, one kit |
| Tree search, full-range long bar | `TS`, 8.456284361° | VALID, one kit |
| Direct trigonometry, full-range long bar | `LS-DT`, 166.047415340° | VALID, one kit |
| Direct trigonometry, cardinal JSON with `--continuous-rotations` | `LS-DT`, 166.047415340° | VALID, one kit |
| Tree and trigonometry flags both false, short cardinal bar | Automatic selection returned `LS-DT` | VALID, one kit |
| Relative positions and `exact`, long cardinal bar | Native `item fit` presolve reported an infeasible singleton | No candidate |
| Relative positions and `exact`, long full-range bar | Native proof flag false and zero packed items | No candidate |
| LP local search with `highs`, short cardinal bar | `LS-LP` | VALID, one kit |
| NLP local search, mixed polygon/disk | Native separator requires line segments | No candidate |
| BBO local search, short mixed polygon/disk | `LS-BBO` initialization produced a full witness | VALID, one kit |
| Global NLP explicitly enabled | Native binary reports `requires SCIP` | No candidate |
| Relative positions and `exact`, two 3100 × 1400 mm cardinal rectangles | Native `TSRP` proof for both copies. Each fits alone, while both horizontal extents sum to 6200 mm and both vertical extents to 2800 mm. | No candidate |
| NLP local search, two 2700 × 1400 mm cardinal rectangles | Native model reports `Knitro not available` | No candidate |
| BBO local search, same two rectangles | `LS-BBO it 0` | VALID, one kit |
| LP local search, same two rectangles | `LS-LP it 0` | VALID, one kit |

## Proof scope and result admission

Ordinary tree search uses a bounded queue and approximate shapes. Direct trigonometry uses a finite orientation set and heuristic disruption and separation. A miss, timeout, empty certificate or exit code does not eliminate any R0.7 target. The long-bar fixture illustrates the gap between an infeasibility claim for a cardinal model and feasibility under the project's rotation rules.

Native `Output.IsProvenInfeasible`, `IsProvenInfeasibleLabel` and `InfeasibleSubset` refer to the native model and its presolve or search. The cheap item-fit and one-dimensional relaxations can report proof before the selected search starts. Relative-position search can report an exhausted discrete-orientation relaxation for supported single-bin feasibility and can bound the open-dimension objectives. The relaxation ignores fixed items and item-item spacing. Its solution builder declines to emit a witness when those constraints are present. Interval orientations or interrupted search yield Unknown. The SCIP-dependent global algorithm has a narrower supported domain even in a build with SCIP, including one convex polygonal bin without defects or fixed poses and polygonal items without mirror choices.

A1.2 should retain native proof metadata for diagnosis and keep the existing certified all-angle R0.7 bound independent. Admit a proposal only after exact quota import and independent `VALID` on the bytes that would be committed. A native upper bound or proof would need a separate audited reduction and independently replayable certificate before it could prune R0.7 targets. [Relative-position search](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/src/irregular/tree_search_relative_positions.cpp#L1683-L1826) · [Global NLP supported domain](https://github.com/fontanf/packingsolver/blob/43062ab1acda30b605fb406e0318a6a2eee1dbb0/src/irregular/global_nonlinear_programming.cpp#L501-L537)

## Replay

Run the [probe helper](../../../scripts/r07/v061_native_audit.py) with the checkout's `src` on `PYTHONPATH` and the pinned Windows executable. Supply a fresh private output directory and the shared benchmark host lock.

```powershell
python scripts/r07/v061_native_audit.py <pinned-exe> <new-private-output> --affinity 0x80000 --host-lock <shared-host-lock>
```

Local evidence is under `experiments/V061/A0-A1/private/` in the workspace. The final replay acquired the same host lock used by the factorial benchmark after that benchmark completed. `A1.1-native-probes-final/` contains 19 native invocations including two help probes, plus 11 isolated verifier tokens for the complete proposals. `A1.1-source/` contains the source digest and blob receipts and PE imports. All fixtures use generated inputs.
