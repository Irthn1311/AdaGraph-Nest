# A2.6d D6 batch AABB kernel

The D6 ILS incident score iterates over the layout at every proxy move. The existing pair scorer already discards AABB pairs outside the buffered 1 mm gap. This kernel batches those same binary64 comparisons over a packed layout in C, keeps ascending index order and hands the surviving indices back to the existing GEOS pair scorer. Native calls check time between groups of at most 512 boxes. Compiler options disable contraction and fast-math. The tests exercise threshold boundaries, multi-chunk queries, movement and the exact penalty-map equivalence for mixed polygons and disks.

`adagraph_nest.r07.v062_kernel.run_d6_batch(problem, *, target_k, deadline, seed, source=(), library=None, profile=None, variant="ils")` opts into the batch layout through the existing ILS profile factory. A missing library or an incompatible ABI selects the Python broad-phase reference. The original D6 solver remains the comparator; its Python incident loop and the batch Python reference have different instrumentation and call structure. The strict proposal gate and isolated verifier use the existing code. No change to native PackingSolver or its Boolean operations is implied by this D6 kernel.

## Fixed work, action replay and correctness

Seven rounds evaluated 256 queries over one archived 150-pose development layout. Both implementations returned the same 796 candidate pairs. Median fixed-work query time was **17,881 ms in Python and 2,485 ms through the native batch** (7,20×). These numbers include the batch query call and construction of the returned index list. The bulk layout buffer is already prepared at this boundary. The separate action replay charges source reconstruction, layout creation and serialization.

Two archived development layouts had 150 and 442 source poses. Three arms ran per layout with the same outer six-second allowance. None of the six attempts reached a verifiable next-kit proposal. Relative to Python batch, native recorded 4.045 vs 3.674 lookups on the smaller case and 4.274 vs 3.341 on the larger. Batch lookup wall fell from 0,326 to 0,092 s and from 0,676 to 0,096 s respectively, while the subsequent GEOS work still dominated. These counts are achieved work under a deadline. The evidence supports a kernel speedup and leaves improvement in `WA` and time to a valid result open.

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
