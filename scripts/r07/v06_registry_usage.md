# S16 offline score registry

Run the module with the R0.7 reference Python and this checkout's `src` on
`PYTHONPATH`. Use a new private output file for each completed phase.

```text
python -m adagraph_nest.r07.v06_registry --manifest PHASE/manifest.json --ledger PHASE/runs.jsonl --output PRIVATE/PHASE-registry.json --baseline v05-certified-d6
```

The manifest declares the cases, seeds and arms. Supply the final ledger from
the same phase. The registry requires one row per case, seed and arm and
rejects missing, duplicated and unexpected rows. It reads verification and
profiling files next to the final row's staged `input_path`, including a
selected retry. Use `--ledger-sha256` to bind a previously frozen ledger digest.

Add `--inventory PATH` with the v0.5 `official-all-ranked.json` or another case
register of the same shape for a population-wide landscape. The registry parses
and checks every inventory input by SHA-256 and reports coverage separately
from scores. Add `--require-full-inventory` when every inventory case is
required in the phase. Add `--bounds-ledger PATH` for the S14 JSONL census. The
registry recomputes the v0.5 baseline bounds and binds S14's reported bounds by
case, input SHA-256, canonical problem digest and local model. Keep the
producer's bounds summary and ledger SHA-256 with the registry. Add
`--bks-index PATH` to link v0.5 BKS tiers. The referenced capsules are hashed and
replayed offline. Above-BKS scores identify possible updates for subsequent
capsule import.

Every final run has credited kits and exact WA in mm². A verified empty output
and an execution failure each score zero with full sheet WA. Their run statuses
are distinct. A valid claim with missing or mismatched verifier evidence is an
evidence failure with the same score penalty. Arm aggregates give both the
penalty-inclusive denominator and results restricted to the archived
independent valid tokens. Treat intermediate trajectory timestamps as
reconciled solver reports. Fields with no observed profile sample have a
coverage count of zero. Parent, child and verifier timings can overlap, and
fallback counts count recorded signals across receipt and trace sources. The
registry includes case IDs and content hashes. Keep it inside the workspace.

The manifest, ledger, optional census and BKS index have source hashes. The
registry payload digest hashes the compact, key-sorted ASCII JSON plus newline
with `registry_payload_sha256` omitted. The registry reads the existing
independent verifier tokens and checks their file, model and score bindings.
Full geometry replay applies to the linked BKS capsules.

## Full120 cross-phase bundle

After both `full120-baselines` and `full120-v06-challengers` close as complete,
assemble them from the campaign stage directory.

```text
python scripts/r07/v06_registry_merge.py --stage experiments/V06 --inventory experiments/V05/data/official-enriched/official-all-ranked.json --output experiments/V06/full120-registry-private
```

Use workspace-absolute paths or paths that resolve from the current directory.
The assembler uses `official-finalists-freeze.json` and
`finalist-development-120/runs.jsonl` from the stage by default. The official
cohort must contain all 1,000 original IDs and input hashes. Both full phases
must match the frozen seed, 120-second budget, reference model, and Windows
P-core efficiency class. The assembler checks the archived schedule, pinned
recipe, completion status, attempt receipt and both JSONL views against each
phase's read-only SQLite checkpoint. A stale or incomplete source rejects the
bundle.

The bundle contains `registry.json`, a merged manifest and final ledger,
`merge-context.json`, the archived source metadata and ledgers, and
`SHA256SUMS`. The context identifies the original phase for each arm and the
single measured arm backing each frozen report role. If two roles share a
recipe, they use one set of runs. Final failures remain in the merged ledger
and score zero kits with full-sheet WA. The source attempts and their output
files stay at their existing paths. Rebuild with the assembler to check the
sources again. The design tag `official-full120-cross-phase` records that
quality comparisons pair the same case and seed across separately executed
phases. Runtime comparisons are descriptive across phases.

Every official input has a `new_bks_120s` entry. An entry with an independent
valid result comes from the highest kit count in the completed full120 bundle.
Its reference SHA-256 identifies a compact record containing the original
manifest and ledger hashes, input/attempt paths, candidate bytes hash and
verifier token hash. Use `references_by_sha256` inside the top-level
`new_bks_120s` section to resolve it. The registry includes a verified empty
layout when that is the best valid result. Inputs without any credible result
record `no_credible_output`, with null verified count and reference. The
population score charges each such input exactly 9,000,000 mm² once and
reports that penalty separately as an exact WA interval. Arm totals charge
failures per measured invocation.

The assembler discovers the sibling `V05/bks-index-private.json` when
present. Use `--bks-index` to select an explicit historical index. Its raw
index is archived, and independently replayed historical entries, including
`long`, remain in each case's separate `bks` field. Local proven optimality
requires a current independently verified result that matches a recomputed
certified bound for the same canonical problem and fitted-solid model.
A tighter S14 census match is pending until its certificate can be replayed.

## Official rules and reference compatibility

The source review used the authorized copies in
`tasks/AdaGraphNest_PC_Handoff/reference/official_originals`. Both DOCX files
are dated 02 December 2026 and cite plan 08-KH/ĐTN-CNTT. The full hashes identify
the copies audited here.

| Local source | SHA-256 |
|---|---|
| `02 - Đề thi IT Hackathon 2026.docx` | `511ef0f3e1c1ec8619829656599d02dca25207329b795cc5e7af36cc8b0645e0` |
| `The_le_cuoc_thi_IT_Hackathon_2026.docx` | `70df02357140a55676b7565fc13c2180ec1f6d278243a908908b3ea56b082d8a` |

| Topic | Official document | Local reference and remaining check |
|---|---|---|
| Input and geometry | The problem specifies a 6000 × 1500 mm sheet, at most 30 types and 40 pieces per kit, and simple CCW polygons of 3 to 256 vertices or integer-radius disks. It allows continuous rotation and translation without reflection. Kit quotas must be exact. | R0.7 parses this input shape and sizes. It applies positive rigid fit and preserves vertex order. The local parser explicitly enforces wire fields, unique IDs and complete quotas. The judge's behavior on edge cases in input and output parsing needs direct evidence. |
| Output | The example uses a JSON `placements` object with integer `set_id`, `piece_id` and ordered polygon `vertices` or disk `center`. Official evaluation uses vector geometry. | R0.7 reads that envelope. Malformed placements and incomplete quotas invalidate the local output. |
| Geometry tolerance | The task describes comparing submitted vertices to a best rigid fit and then checking that fitted outline. It uses double precision and ε = 0.000001 mm for fit residual, wall and interpiece spacing. Nominal spacing is 1 mm between pieces, with touching the sheet edge permitted. | The fitted-solid model targets the same nominal constraints. Exact rational operations and outward enclosures may return `UNKNOWN` at boundaries. A local `VALID` result cannot establish agreement with the official double implementation. |
| Empty, invalid and timed out | An empty placement list is valid with zero kits. The scoring section assigns full sheet WA to an invalid test or one exceeding two minutes, and includes that WA in the aggregate. Elsewhere the document describes subtracting invalid kits and gives a gap-violation example yielding zero. | The registry applies full sheet WA of 9,000,000 mm² to a failed 6000 × 1500 run. This includes local `UNKNOWN`, execution and cleanup failure, and missing reference evidence. It preserves valid zero as a separate status. The official checker must establish when invalid kits are removed with partial credit and when an entire test is invalid. |
| WA and runtime ordering | The problem defines WA as sheet area minus kits times kit area, totals WA over tests, treats a difference strictly below 0.01 mm² as tied, and breaks ties with runtime. The runtime measurement method is reserved for later publication. | The registry uses exact directed WA intervals and reports matched kit-count wins, ties and losses on each input. This is a research statistic. The official aggregate tie rule, timing boundary, timeout behavior, host constraints and input/output invocation remain open. |
| Research and submission | The problem prohibits using case identity to return precomputed layouts and accessing the network while the solver runs. The rulebook requires disclosure of AI, pre-existing code and third-party license terms. Article 9 discusses both a new final repository with work during the event and continuation from the qualifying product. | The score registry consumes research output offline. Clarify the permitted reuse of the existing solver, external native backends and frozen models with the organizers before using them for submission. |
| Overall competition | Rulebook Articles 15 and 16 set a 100-point rubric across creativity, technical work and AI, viability, demo, presentation and compliance. The jury averages scores to two decimals and applies its own tie criteria. | WA and solve time represent the task-specific measurements. They cannot predict the jury score. |

The problem DOCX names `https://it-hackathon-2026.vercel.app/` as the demo and
publication location for the checker and SVG viewer. The checked-out local
training repository at `74dc598ba24ae50e4b483cc6d452a932927db66c` contains
`README.md` and `train/`. The authorized local documents, task handoff,
training checkout and experiment evidence reviewed here supplied no official
checker executable, source bundle, versioned response sample or timing harness.
The demo URL is recorded from the DOCX and was not queried for this local audit.
The registry checker status is **UNVERIFIED**. Matching the rules text is source
agreement pending checker access. An organizer-provided checker and command
would enable comparisons using synthetic fixtures for empty, partial/mixed-validity
kits, exact 1 mm clearance, near-ε residuals, and runtime/WA ties.

## Prospective near-domain holdout

- Open+Pattern advertises AAMA DXF files under CC BY 4.0 for digitized garments.
  The Swedish M90 air combat jacket and 1971 MA-1 bomber jacket are named jobs.
  Treat the publisher collection as one family even if both jobs are selected.
  Confirm cut lines, physical units, material boundaries and piece quantities
  during conversion. [Pattern library](https://openpattern.io/pattern-library/)
  [Swedish M90](https://openpattern.io/product/swedish-army-m90-air-combat-jacket/)
  [1971 MA-1](https://openpattern.io/product/ma-1-bomber-jacket-1971/)
- GarmentCodeData v2 is an independent ETH Zurich source of generated sewing
  patterns under CC BY 4.0. It can supply a synthetic garment stratum, with
  category and template groups kept together and body-size derivatives treated
  as dependent. Keep its interpretation distinct from original garment jobs.
  [ETH Zurich dataset record](https://doi.org/10.3929/ethz-b-000690432)

These are source leads. Screen exact and near-outline overlap against official
training and all exposed external cohorts, preserve attribution and conversion
provenance, and freeze admitted family/job IDs and case hashes before running
anything on them. No new candidate data or solver outcomes were collected for
this review.
