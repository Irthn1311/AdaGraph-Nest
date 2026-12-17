# Reproduce the v0.4 evidence

Use Windows 11 and the CPython environment described by the repository. Install the package and test extras in a project environment. Use a separately pinned PackingSolver binary for D2 and an environment with Spyrrow 0.10.0 for D3. The adapter verifies its pinned artifacts. See the manifest settings for executable and model hashes. Run each comparison sequentially with the same placement of the reference verifier, worker and external recheck in the budget.

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
python -m adagraph_nest.r07.solve input.json --engine D6 --anytime --sharing off --action-seconds 7.5 --seed 397 --seconds 28
python -m adagraph_nest.r07.solve input.json --engine D6 --anytime --sharing own --d6-variant ils --action-seconds 7.5 --seed 397 --seconds 28
python -m adagraph_nest.r07.benchmark manifest.json evidence-output
```

The sample 28-second solver command belongs to a 30-second outer comparison. Use the benchmark module for identical outer job caps, checking the emitted bytes and collecting cleanup evidence. Portable manifest settings contain explicit executable and model placeholders to bind to the matching artifacts on your machine.

The upstream geometry URLs and SHA-256 values are listed in `scripts/r07/v04_data_sources.json`. Fetch the authorized inputs separately, plus the referenced prior and development data for the geometry screen. Run `scripts/r07/prepare_v04_data.py --help` for the checked converter arguments. The normalized geometry register includes split, source job, provenance and hashes. The earlier ESICUP data conversion is in `scripts/r07/prepare_i7_real_data.py`.

The public package contains verified summary measurements and a portable ledger. Keep the actual checkout Git commit, frozen manifest, input hashes, exact stdout and independent verifier token together when reproducing. The calculator reports rational WA bounds. Its first feasible time is the first verified positive number of kits. The local reference checker is part of R0.7. Official judge compatibility remains open.

Published working-set values are maxima of job-tree samples, around 100 ms apart, with possible shared-page double counting. The commitment high-water counter is a separate native Job Object measurement.
