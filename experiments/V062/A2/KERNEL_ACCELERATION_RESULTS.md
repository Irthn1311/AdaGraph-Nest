# A2.6d D6 batch AABB kernel

The D6 ILS incident score iterates over the layout at every proxy move. The existing pair scorer already discards AABB pairs outside the buffered 1 mm gap. This kernel batches those same binary64 comparisons over a packed layout in C, keeps ascending index order and hands the surviving indices back to the existing GEOS pair scorer. Native calls check time between groups of at most 512 boxes. Compiler options disable contraction and fast-math. The tests exercise threshold boundaries, multi-chunk queries, movement and the exact penalty-map equivalence for mixed polygons and disks.

`adagraph_nest.r07.v062_kernel.run_d6_batch(problem, *, target_k, deadline, seed, source=(), library=None, profile=None, variant="ils")` opts into the batch layout through the existing ILS profile factory. A missing library or an incompatible ABI selects the Python broad-phase reference. The original D6 solver remains the comparator; its Python incident loop and the batch Python reference have different instrumentation and call structure. The strict proposal gate and isolated verifier use the existing code. No change to native PackingSolver or its Boolean operations is implied by this D6 kernel.

## Fixed work, action replay and correctness

KERNEL_MEASUREMENTS_PENDING

## Reproduction

From the lane checkout, use the campaign reference Python with the checkout's `src` on `PYTHONPATH`. The build, fixed-work measurement and action replay take the shared host lock and run their children with the validated E-core mask.

```powershell
$env:PYTHONPATH = "$PWD/src"
$py = "../../environments/python-reference/.venv/Scripts/python.exe"
$archive = "../../experiments/V061/A0-A1/private"
$lock = "../../experiments/v06-benchmark.lock"
$out = "../../experiments/V062/lane-repair-private"
$dll = "$out/kernel-build/v062_aabb.dll"
& $py scripts/r07/v062_kernel_build.py --output "$out/kernel-build" --affinity 0x80000 --host-lock $lock
& $py scripts/r07/v062_kernel_measure.py --archive $archive --run 12 --library $dll --output "$out/kernel-micro" --affinity 0x80000 --host-lock $lock
& $py scripts/r07/v062_repair_replay.py --mode kernel --archive $archive --run 12 --run 7 --library $dll --seconds 6 --output "$out/kernel-action" --affinity 0x80000 --host-lock $lock
```

Build receipts record C source and DLL hashes. The microbenchmark records all samples, the query result hash and independent affinity/cleanup evidence. The action receipts time process startup, reconstruction, solver search, serialization, verification if a proposal arrives, and teardown under the same outer cap. No holdout was accessed.
