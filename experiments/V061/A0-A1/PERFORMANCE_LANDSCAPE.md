# AdaGraph-Nest v0.6.1 performance landscape

A0.1/A0.2 is an offline review of the historical R0.7 development runs on Windows. Exact-byte independent R0.7 verifier receipts are the scoring authority for this review. The official grader and its runtime rules remain unverified. The current phase launched no solver. Reserved holdouts were excluded from selection, calibration and analysis.

## Development cohort

The [case register](CASE_REGISTRY.json) freezes **44 distinct official training inputs**, from the initial estimate of about 40. The final design adds 12 diagnostics to 32 stratified cases. The 32 stratified cases span the ten pre-existing combinations of kit-area quintile and geometry complexity. Every stratum has three cases, plus one each in the lowest-area/low-complexity and highest-area/high-complexity strata. The core sample uses deterministic ordering within strata among cases with a valid terminal row for each of the six historical 15-second arms. It is an instrumented development sample with a historical coverage filter.

The 12 distinct diagnostics comprise three high arm-spread cases, three cases with early observed gain cessation and at least two kits of remaining certified gap, three high certified-gap cases, and three cases absent from the two 15-second ledgers. Plateau labels describe the observed short run. The 12 long-horizon flags select one core case with a high gap per stratum, plus one high-gap diagnostic and one diagnostic with missing screen evidence. The 300-second cohort is for development and diagnosis.

The private runner contract is `experiments/V061/A0-A1/private/CASE_MANIFEST.json`. Each item in `cases` supplies a harness-ready opaque `id`, absolute `input`, `sha256`, `split`, `family` and `metadata`. Subset by `long_case_ids` for the long run. The private `selection-provenance.json` records the source ledger and inventory hashes and the alias joins. The selector verifies all 44 input SHA-256 values against the official training inventory before the freeze. Membership is reproducible from the pinned source ledgers and a fixed within-stratum ordering. The one-time aliases are carried forward by the frozen manifest.

## How to reproduce the evidence audit

From the source checkout, set `PYTHONPATH` to the checkout's `src` and `$workspace` to the workspace containing the historical experiments.

```powershell
python scripts/r07/v061_landscape.py --workspace $workspace
```

The private outputs are:

- `historical-reconciliation.json` with phase coverage, hashes, issues, and paired scores with exact rational waste-area intervals.
- `case-metrics.json` with geometry and certified bounds, independent scores, gain curves and checkpoints when clocks reconcile, terminal status, CPU, wall and job-memory counters, and the observed native and policy receipt signals.
- `bks-provenance.json` with budget-specific verified references, source phase/arm/seed/attempt, exact candidate and token hashes, and replayed v0.5 capsules. Historical mixed budgets are preserved. Exact 120-second references have their own tier. A bound match applies to the local R0.7 model only.

R0 final rows are joined to the original attempt, schedule and SQLite checkpoint. For earlier harness phases, the schedule and pinned raw receipt chain are the join authority. Valid empty layouts score as verified zero kits. Observed terminal failures incur exactly 9,000,000 mm². Missing or unreconciled rows leave a hole in the comparison. Pair summaries use only blocks shared by all arms in the displayed comparison. Gain clocks come from replay of preserved stderr through the harness parser and remain historical parent-reported events, reconciled against the independently verified final output.

## Reconciliation coverage

| Version | Development phases | Terminal rows | Independently valid | Terminal penalties |
|---|---:|---:|---:|---:|
| v0.3 | 6 | 173 | 173 | 0 |
| v0.4 | 17 | 507 | 507 | 0 |
| v0.5 | 14 | 697 | 696 | 1 |
| v0.6 | 14 | 1,647 | 1,639 | 8 |
| **Total** | **51** | **3,024** | **3,015** | **9** |

Every terminal row in scope reconciled. The 3,015 valid rows also reproduced their reported gain trace. The private phase audit pins each manifest, schedule, provenance record and final ledger by SHA-256. For checkpoint-backed phases it also pins the attempts ledger and SQLite snapshot. Each valid row binds the staged input, raw stdout, stderr and normalized timeline to preserved bytes, plus the candidate, verifier token, verifier stderr and invocation receipt from the independent recheck. BKS provenance records the historical checkout, exact budget, seed, arm and attempt alongside its candidate and token hashes.

The registry includes all 1,000 official training inputs for geometry and bounds plus 22 other historical development cases. Only 311 of the official inputs have an observed verified BKS candidate in the audited anytime ledgers. Coverage by budget tier is 278 cases at up to 15 s, 51 above 15 s and below 120 s, 55 at exactly 120 s, and one above 120 s. Tier counts overlap. Sixteen archived v0.5 BKS capsules for 13 official problems independently replayed. Of the 44 frozen cases, 41 have at least one historical valid result at up to 15 s, and 15 have one at exactly 120 s.

## Historical evidence across versions

| Version | Evidence retained for this review | What it establishes |
|---|---|---|
| v0.3 | The 8 s, 16-arm development screen and a three-arm 120 s replay. [Historical evidence](../../../research/system-v03/EVIDENCE.md) | The three long runs tied at four complete kits on one case. It is an early baseline for exact-byte verification and dispatch, with one long development case. |
| v0.4 | Matched D6 search and sharing variants, Graph repair, and adaptive-policy diagnostics. [Historical report](../../../research/system-v04/REPORT_VI.md) | At 18 s, D6-ILS warm delivered 28 kits versus 19 for D6-base across eight cases. Search and warm start changed together in this comparison. A controlled 120 s case showed an additional late gain, which motivates longer clocks. |
| v0.5 | Native adapters, quotas, certified D6, action profiling, and historical BKS capsules. [Historical report](../../../research/system-v05/REPORT_VI.md) | The 120 s quota ladder reference improved on the original knapsack objective as evidence for direct complete-kit search. The three-case quota ladder replay reached 48 kits and 9.394147 m² WA. The sample was small. |
| v0.6 | R0 benchmark checkpoints, Packing variants, Dual, Graph, matched finalists, resource evidence and the certified bounds census. [Public progress](../../../research/system-v06-progress/README_VI.md) | The operating-points and short-vs-long results below are fixed historical development observations. Learned modes used fallback throughout the published policy ablation. |

The 1,000-case certificate census totals 22,148 kits as an upper bound and leaves the strongest v0.5 bound unchanged on every official training input. A large observed gap quantifies certificate headroom. Closing it within the time budget remains an empirical question.

## Matched performance on the observed v0.6 blocks

Each cell gives complete kits and total WA in m², using the upper endpoint of the exact interval rounded to three decimals. The table preserves the full penalty for observed terminal failures. Each row has its own input set and runtime profile.

| Historical phase | Common blocks | v0.5 certified D6 | v0.5 quota ladder | v0.6 Packing bound + orthogonal | v0.6 Dual switch-online |
|---|---:|---:|---:|---:|---:|
| Official training short screen, 15 s | 129 | 858 / 798.354 | 753 / 815.691 | 1,240 / 628.653 | 889 / 776.736 |
| Development mechanisms, 30 s | 12 | 96 / 63.642 | 104 / 56.239 | 152 / 39.466 | Switch, 103 / 58.892 |
| Finalist development, 120 s | 8 | 87 / 36.805 | 134 / 19.573 | 138 / 18.418 | 82 / 35.949 |
| Controlled finalist replay, 120 s | 3 | 32 / 12.695 | 49 / 7.846 | 51 / 7.272 | 29 / 13.564 |
| Official training tranche, 120 s | 30 | 300 / 146.132 | 464 / 73.394 | 434 / 83.311 | 243 / 166.189 |

Packing bound + orthogonal had lower WA than the quota ladder on **120 of 129** official 15 s blocks, with one loss and eight ties. On the **30** common official 120 s blocks, it won two, lost 14, and tied 14. Both Packing arms finished valid on the common official 120 s blocks. D6 had one terminal failure and Dual two. Graph and the full-exploration Dual arm had 453 and 610 kits respectively on the same 129 short blocks. The earlier 8-case 120 s finalists and 3-case controlled replay favor the new Packing arm. Their distinct samples and profiles matter for interpreting the reversal.

The paused official ledgers contain **1,054/6,000** short-screen rows (530 baseline and 524 challenger) and **160/4,000** 120 s rows (96 baseline and 64 challenger). These counts come from the preserved final ledgers and matching SQLite snapshots. The earlier public progress table captured the short challenger phase at 461 rows. The final population score is still open. The 44-case development selection, including the 12 long cases, supports examining early gain, late completion, and persistent gaps while keeping both Packing references. Independent validation remains a separate phase.

## A0–A1 headroom update

All 12 horizon cases have a terminal BKS witness both within 120 s and above 120 s. The maximum residual certified gap fell from 13 kits to eight. The median residual gap is 4.5 kits in both tiers, and neither tier has a witnessed optimum on these 12 cases. The measured median terminal no-gain interval for cardinal-direct rose from 62.59 s in fresh 120 s invocations to 239.18 s in fresh 300 s invocations. This is a signal to test repair or broader orientation proposals on specific cases with residual headroom. It establishes headroom relative to the available certificate. [Headroom and tier definitions](EXPERIMENT_LEDGER/headroom.json)

The updated private BKS view combines the preserved historical catalog and a per-case campaign overlay. The overlay ties each credited witness to the exact candidate and verification receipt, and retains ties and timing metadata. Public evidence pins both inputs by digest. The historical coverage over 1,000 official inputs and the 12-case update have separate denominators. [Evidence index](EXPERIMENT_LEDGER/evidence-index.json)
