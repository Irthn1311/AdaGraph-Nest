# AdaGraph-Nest — P0 research handoff (2026-12-17)
Preliminary implementation for IT HACKATHON 2026. This package is **not** the full planned AdaGraph-Nest method, nor a contest-certified submission.

## Files
- `geometry.py`: independent double-precision geometry validator, GEOS C API via ctypes; rigid fit, clearance, circles and set counts.
- `solver.py`: two conservative bounding-box placement baselines (greedy and portfolio). B0 uses only AABBs and does not exploit concavities.
- `benchmark.py`: pilot runner, reports validity, sets, WA, time and area bounds.
- `sparrow_adapter.py`: provisional JSON adapter for inspected Sparrow main / Jagua 2.0 schema; not executed against a real Sparrow executable here.
- `test_geometry.py`: 12 local tests, including true narrow-phase polygon/circle checks and mock adapter test.
- `data_manifest.json`: original repository paths and GitHub blob SHAs of 12 sampled official training instances.
- `results/metrics.csv`, diagnostics, example generated layouts, `layout_comparison.png`: real pilot evidence.
- `DESIGN_P1.md`: source audit, design decisions and next-stage work.

## Reproduce
Python 3.10+ plus GEOS C runtime (e.g. Linux libgeos-c1v5). No internet is needed at solver runtime.
Obtain official dataset before execution using:
```bash
git clone https://github.com/miqua2308/ITHackathon.git official_dataset
python -m unittest -v test_geometry
python benchmark.py --data official_dataset/train --seconds 3 --out full_results
```
For the exact pilot, copy only the 12 file paths listed in `data_manifest.json` from official_dataset/train into a separate directory and use that directory as --data. Raw official input files are not redistributed in this package. The baseline does not read filenames as input features.
```bash
python solver.py path/to/instance.json output.json --seconds 3 --mode portfolio
```
The benchmark timer includes search + local validation, but not JSON serialization and input parsing; the search uses a cooperative time cutoff, not a hard subprocess watchdog. This is a research harness, not final 120-second enforcement.
The recorded run used 3 s search budget, seed 555, no Sparrow; switching to lazy iterators after the pilot prevents materializing enormous lists without changing candidate order.
All 24 outputs passed the independent validator. The browser demo was accessible, but the official checker executable/source and parity are not established. The official competition's rules regarding external code remain to be checked.

## Sparrow adapter (candidate, not benchmarked)
Use a pinned source version, not unpinned main. Inspected Cargo.toml on main declares Sparrow 0.3.0 and jagua-rs =2.0.0, while README mentions 1.0.0. Inspect lockfile, build and preserve upstream MIT / MPL-2.0 notices. Rust >=1.90 according to inspected repository.
```bash
python sparrow_adapter.py encode instance.json 10 sparrow_input.json
# Run built Sparrow CLI with -i sparrow_input.json -t 30 -s 555 --workers 1.
# CLI phase time omits construction/IO; use parent monotonic deadline/watchdog.
python sparrow_adapter.py decode instance.json 10 result.json --sparrow-result output/final_target_10.json
```
If the target is not found feasible within a deadline, it is **not** a proof of infeasibility. Keep the previous validator-approved layout. Decoder is fail-closed. Margin values are preliminary and need calibration, especially for near-boundary placements and circles. Circle polygonization is conservative for search; exact circles are checked on export.

## Pilot metrics (12 training files, not held-out)
Greedy: 184 complete sets, total WA 39.651071 m², utilization 63.286%, 12/12 valid.
Portfolio: 193 complete sets, total WA 35.920145 m², utilization 66.741%, 12/12 valid.
8 wins, 4 ties in set count. WA reduction 9.41%. This measures only a weak-to-less-weak baseline, not a new research contribution. No claims of outperforming Sparrow or of generalization.
