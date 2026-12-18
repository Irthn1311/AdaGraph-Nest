# A2.6c native verifier performance

A0–A1 reported a median 4.546 s for two verifier invocations on the same action, and isolated replay showed that six layouts from the cutoff cohort were valid. On the 10 archived development layouts measured here, replacing eligible exact gap predicates with the C++ filter gave a median paired **4.98× candidate-verification speedup** and **4.20× fresh-process wall speedup**. Every result matched its exact counterpart and preserved token. [A0–A1 bottleneck decomposition](../../V061/A0-A1/BOTTLENECK_DECOMPOSITION.md) · [Implementation and parity](NATIVE_VERIFIER_PARITY.md)

## Matched development replay

The BKS sample uses the lowest and highest verified kit counts among eligible A1 horizon witnesses in each tier, excluding already selected candidate hashes when stepping from `le120` into `long`. The cutoff replay uses all six distinct finalist-development candidates from the earlier diagnostic. It uses the preserved posthoc exact token even when no token was published by the original deadline. The two sample groups total 10 distinct problem/candidate pairs. There were 12 paired measurements with complete result equality and zero false accepts, including a repeated first BKS layout and a spot check after adding recoverable FFI-error handling. The table and aggregates use the first measurement per layout.

| Archived source | Verified kits | Placements | Exact candidate s | Hybrid candidate s | Exact process s | Hybrid process s | Native / exact gap pairs |
|---|---:|---:|---:|---:|---:|---:|---:|
| BKS ≤120 s, lower count | 9 | 270 | 10.366 | 2.049 | 10.828 | 2.620 | 483 / 0 |
| BKS ≤120 s, higher count | 35 | 630 | 10.431 | 2.203 | 10.739 | 2.494 | 1,120 / 1 |
| BKS >120 s, lower count | 10 | 300 | 6.353 | 1.298 | 6.658 | 1.595 | 577 / 0 |
| BKS >120 s, higher count | 30 | 540 | 14.321 | 3.011 | 14.685 | 3.350 | 1,107 / 0 |
| Cutoff 0 | 14 | 406 | 5.241 | 1.303 | 5.560 | 1.783 | 554 / 0 |
| Cutoff 1 | 8 | 232 | 4.633 | 0.913 | 4.952 | 1.246 | 360 / 0 |
| Cutoff 2 | 12 | 324 | 6.499 | 1.210 | 6.809 | 1.523 | 514 / 0 |
| Cutoff 3 | 14 | 238 | 5.898 | 1.162 | 6.247 | 1.466 | 445 / 0 |
| Cutoff 4 | 16 | 272 | 6.428 | 1.360 | 6.735 | 1.755 | 487 / 0 |
| Cutoff 5 | 18 | 270 | 5.586 | 1.082 | 5.880 | 1.390 | 403 / 0 |

The first pass certified 6,050 of 6,051 pairs selected by the Python sweep. Median exact narrowphase time was 5.061 s. The hybrid's entire gap stage took a median 149.8 ms including a median 30.2 ms in Python marshaling and 6.3 ms in the FFI call including C++ execution. With the gap cost reduced, fit and walls were the largest measured hybrid stage at a median 928.4 ms. Candidate verification includes output hashing, parsing, fit, walls, gap checks and scoring. Process wall additionally includes interpreter startup, DLL hash/load, raw-file reads, reference input parsing, receipt serialization and ordinary subprocess return. Hybrid DLL hash/load took a median 1.45 ms.

Median peak working set was 33.31 MiB exact and 33.21 MiB hybrid. Across the 10 pairs the hybrid-minus-exact working-set difference ran from −0.43 to +0.48 MiB. Median peak pagefile usage was 23.65 MiB exact and 23.86 MiB hybrid. These are OS process high-water metrics from fresh workers, including the interpreter, loaded DLL and marshaled buffers. The scripts used one inherited E-core with validated process mask `0x80000`, system mask `0xfffff`, and alternated which implementation ran first by sample and repeat index. Each invocation was capped at 50 s. The host was an Intel Core i7-12700H on Windows build 26300 with CPython 3.13.9.

The paired speedups ranged from 4.02× to 5.37× for candidate verification and 3.12× to 4.47× for process wall on first passes. On the repeated BKS layout the candidate speedup was 2.59×. These are descriptive microbenchmarks on purposely selected, valid archived layouts with shared machine load. Close gaps, early invalidity and the Python parse/fit costs can limit or reverse the savings on other populations. The measurements establish no new solver score, deadline outcome, holdout result, or authoritative grader parity.

## Build and provenance

The benchmark used MinGW-w64 x86-64 UCRT GCC 13.2.0 (Brecht Sanders r5) with one build process pinned to the same E-core. It links against Windows system/UCRT imports and uses no external geometry library. The measured DLL and an independent rebuild in a different directory matched byte for byte after supplying the measured preferred image base explicitly. Pinning the image base in the recipe avoids the linker deriving a different base from a different output path.

| Item | SHA-256 |
|---|---|
| `verifier.cpp` | `38807b98a8b21814508fff9fa5f5a799f6356ac5bc74545d681587048bd84640` |
| `g++.exe` | `f2a4ebb3f7727628ce556fdbde69d10eaf9047dac2529b98dc424018c96f13d9` |
| `agn_v062_verifier.dll` | `d37878736feb689b63972c29fc637ae5a16aa27a0dc48ee71c292378e87e7a3b` |
| A1 private BKS index used for selection | `4681993d980565b4e29a847f79da586bcae2219210fbe8bb1c9ffbfc8b70d85e` |
| A0 private cutoff diagnostic index | `96e90237449f4f1d067d2d42db03b5023d3f9ad44062fb003993f68bd67f45ce` |

The DLL and private paired JSON receipts are under the workspace's `artifacts/v062-verifier/`, outside Git. The receipt files are `bks-0.json` through `bks-3.json`, `timeout-0-2.json`, `timeout-3-5.json`, and `final-wrapper-spot-check.json`. They retain each input/candidate digest, result, memory high-water and stage timing. Keep these receipts with the local archive because they include private paths.

## Reproduction

From the specified worktree in PowerShell, with the reference environment and development archive available:

```powershell
(Get-Process -Id $PID).ProcessorAffinity = [IntPtr]0x80000
$env:PYTHONPATH = "$PWD/src"
$build = (New-Item -ItemType Directory -Force ../../artifacts/v062-verifier-replay).FullName
$dll = Join-Path $build 'agn_v062_verifier.dll'
& C:/mingw64/bin/g++.exe -std=c++17 -O3 -DNDEBUG -Wall -Wextra -Werror -shared `
    -static-libgcc -static-libstdc++ '-Wl,--no-insert-timestamp,--image-base,0x352450000' `
    native/v062_verifier/verifier.cpp -o $dll
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$pin = (Get-FileHash -Algorithm SHA256 $dll).Hash.ToLowerInvariant()
$env:AGN_V062_TEST_LIBRARY = $dll
$py = '../../environments/python-reference/.venv/Scripts/python.exe'
& $py -m pytest -q -rs tests/r07/test_v062_native_verifier.py tests/r07/test_verifier.py `
    tests/r07/test_problem.py tests/r07/test_search_geometry.py
& $py native/v062_verifier/replay.py --library $dll --library-sha256 $pin `
    --stage ../../experiments/V061/A0-A1 --cohort bks --first 0 --count 1 --repeat 2 `
    --output (Join-Path $build 'bks-0.json')
```

Replay BKS indices 1, 2 and 3 in separate one-layout invocations with one repeat. Replay the six timeout samples using `--cohort timeout --first 0 --count 3` and `--first 3 --count 3` with one repeat and fresh paths. Schedule the invocations serially. The final focused test run had 116 passed and one optional archived I4/I5 probe skipped because that campaign was outside the replay selection.
