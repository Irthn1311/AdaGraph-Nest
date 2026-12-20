# Team-native phase diagnostic

Use a separate private build directory for the diagnostic executable once an isolated E-core slot is assigned. The existing [build script](../../../../scripts/r07/v064_team_build.py) records the checkout, source and binary hashes. The native switch is `--profile-phases on`. Omission and `--profile-phases off` use the normal search and output paths. Keep the native recipe, input, seed and time budget fixed for a comparison. Use `--threads 1` in a single-core slot. Optionally pass `--first-proposal first.json --checkpoint previous.json` in a fresh run directory to measure both file paths.

## Receipt v1

Read the JSONL event `team_phase_profile` from native stderr. A normal completion emits one receipt after final stdout and any previous checkpoint write. The Python adapter can keep using its existing events. A process killed before the receipt may leave this measurement missing.

- `schema_version` is `1` and `clock` is `steady_clock`. All `*_us` values are integer microseconds. Offsets start just before input loading, after CLI validation.
- `search_budget_us` is the allocated time also reported in seconds by `team_search.search_seconds`. `phases.search_wall.elapsed_us` is the elapsed time from entering the search block through worker joins, after setup and optional seed import.
- `input_bytes` counts native input bytes. `wall_through_output_us` measures from the common time origin through the final output writes. External process launch, Job cleanup and reference verification have their own clocks.

Each `phases` entry has `calls` and `elapsed_us`. An entered block counts even if it exits early. Worker durations are sums across threads. Nested phases overlap, so the phase times cannot be added to derive process wall time.

| Phase | Measured work |
| --- | --- |
| `input_read`, `problem_setup`, `seed_import` | Native file read, JSON parse and shape/setup work, optional movable seed import, respectively |
| `motif_preparation`, `search_wall` | Motif preparation on the cold path and overall measured search wall time, respectively |
| `tile`, `interleave`, `compact` | Construction calls and the clean layout compaction kernel |
| `optimize`, `strip_build`, `strip_compress` | Repair search, its oversize strip construction block and actual `Repair::compress` calls |
| `repair_setup`, `repair_sweeps` | Repair initialization with insertion, and the sweep loop including scoring, moves, GLS and any cluster disruption. One call counts one timed block. |
| `offer` | Native proposal screening, incumbent lock and update, including an early file write if triggered |

`native_proposals` records `retained_updates` including equal-quota improvements to span, `quota_increases`, `max_poses` and `first_update_us` / `last_update_us`. The offsets are null when there is no retained update. Imported seeds contribute to neither update counter. The values describe the native search incumbent, before independent admission.

`writes` contains `first`, `previous` and `final_stdout`. A skipped write is null. Each attempted write records `n`, `poses`, `bytes`, `started_us`, `total_us`, `serialization_us`, `flush_or_close_us` and `success`. Byte counts describe the logical JSON accepted by the stream buffer before any platform newline translation. Serialization includes stream writes. Total time also includes any open and first-proposal rename. Success reflects stream flush or close, plus atomic rename for the first file. The receipt contains timing and count metadata only.

The diagnostic adds timer and output-counting overhead. Keep diagnostic runs out of the frozen ADA-DO-04 ledger. Use the Python probe from this checkout to stage the problem and independently recheck exact wire bytes.

```powershell
$env:PYTHONPATH = Join-Path $PWD src
python scripts/r07/v064_team_phase_probe.py INPUT.json --binary PROFILE.exe --output NEW_DIRECTORY --affinity 0x80000 --seconds 8
```

The profiled Windows build passed all ten Team-native fixtures, including the two native tests for retained early proposals and movable warm seeds. Two eight-second official-development diagnostics on E19 returned valid final quotas of 29 and 11. They ran during the P-core throughput campaign. No resource or timing comparison against the frozen binary is inferred from these diagnostics.

| Input | Search wall | Repair sweeps | Native first proposal clock / quota | Final wire quota | Conversion | Reference recheck |
|---|---:|---:|---:|---:|---:|---:|
| `set_000326.json` | 7.982 s | 4.314 s | 0.089 s / 26 | 29 | 0.149 s | 10.769 s |
| `set_000495.json` | 7.981 s | 4.515 s | 0.109 s / 10 | 11 | 0.126 s | 9.241 s |

The first proposal clock describes a native snapshot write. The independent Python oracle verified the final wire quota in each diagnostic. The worker repair sweep times are nested within search wall. [Phase receipts](diagnostic-summary.json)
