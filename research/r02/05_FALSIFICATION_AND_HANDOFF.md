# R0.2 — Falsification plan and PC handoff

Status: planned only. No new execution, test result, or score claim in R0.2.

## Gate 0 — Rules and reproducibility before changes

1. Obtain official rules ("03 - Thể lệ IT Hackathon.docx"; metadata visible but download succeeded only for specification, not rules on 2026-12-17), official data package and checker. Register exact versions and private local hashes for provenance; never use hashes to select test-specific prebuilt answers.
2. Ask organizers about third-party full optimizers, offline learned weights/training, external datasets, process startup/finalization time, number of available CPUs/RAM/GPU, runtime resolution, output precision, circle/original polygon checker and interpretation of invalid set vs invalid test. No assumption of permission from geometry-lib examples.
3. Pin compiler/dependencies, legal license notices, hardware and build config. Confirm target native support for gap, circles and rotations in available backend versions. Prepare portable executable, no network at submission runtime.
4. Checker parity unit suite on original geometry: exact 1mm gap and just below/above epsilon, wall touch and tiny outside, rotated/reflected asymmetric polygon, winding/order/count preservation, collinear edges, circles/circle-polygon, transform fitting perturbations and decimal serialization, missing/duplicate type, duplicate set id within same type where quantities require multiplicities, extraneous set, empty list, independent interleaved sets. Compare trusted official checker against own validator; official is authority. Clarify input units and output constraints. Test timeout and forced termination handling; valid incumbent must survive.
5. Deterministic per-instance seeds from declared run configuration, not test identity to retrieve layout. Record invocation and output. Freeze source versions, track evidence and failed runs. No full-fledged implementation in current cloud phase.

## Gate 1 — Baselines and workload characterization

Previous P0/P1 tiny experiments are diagnosis only: R0.1 recorded 12 reused training instances; P1 graph repair vs extra Sparrow produced 209 kits on both sides (1 win/10 ties/1 loss), unequal measured time, joint vs single demonstrated same selected-case result. These do not establish gain or generalization.

After PC access:
- Inventory complete supplied dataset by permitted geometric and demand features (m, sum q, vertices, circle ratio, concavity, area demand, size variation, symmetry, type-count imbalance, fallback difficulty). Confirm mismatches between statement and dataset README empirically.
- Deduplicate/group closely related families; split into development and held-out groups prior to tuning. Avoid identical template variants in dev/holdout. Public training remains public-training data; no claims about hidden official tests.
- Start with 20–30 representative development instances, with genuine hard cases and varied families, selected by frozen features before outcomes. Run baseline parity/feasibility and screen computational budget. Calibration separate from heldout. P0/P1 instances can be dev only.
- Screen full B0, B1S, B1P and relevant B1PK/default/periodic on predeclared budget(s). Choose strongest *eligible* baseline(s) and document why. If unavailable, record actual limitation. One small seed for rapid screening is acceptable; not final evidence.
- Avoid overfitting to small samples: final held-out comparison target 50–100+ instances across families, increase to full available set if practical; at least 3 seed repeats for stochastic candidates. Stochastic seeds fixed in advance; aggregate by instance, not treating repeats as independent.
- Equal wall-time/CPU cores and memory. Compare 5/15/30/60/120s budgets if practical; main fixed cap is 120 s, with provisional inclusive startup, parsing, construction, validation, serialization and output deadline. Avoid process oversubscription and other workloads; hardware and warm/cold status recorded. If official timer differs, rerun under correct interpretation. No exact claim about runtime from GitHub Actions.

## Gate 2 — Causal experiment, not a patch series

| Experiment | Control | Treatment | Reads |
|---|---|---|---|
| E1 objective | occupancy-oriented utility + same exact caps | deficit-conditioned utility | kit count, missing-type progress, candidate/release/reinsert costs |
| E2 grounding | random and geometric LNS | pocket/blocker core vs quota-aware core, single/joint as variants | Δn per episode and whole run; check all neighborhoods use same geometry |
| E3 motif | none, same-type, ordinary mixed types | quota-aware mixed motif choices | complete kits, validity, preprocessing and expansion time; PackingSolver periodic comparison |
| E4 scheduling | static equal time, best fixed, built-in portfolio | adaptive rule, then ALNS/bandit if promising | cumulative WA vs time, net selection overhead, regret vs measured fixed comparator |
| E5 integration | strongest single baseline, best two modules | combined candidates, factorial targeted controls | heldout total WA and validity; isolate interactions |
| E6 scale | best valid algorithm on reference CPU | profiled cache/SIMD/parallel optimization if needed | end-to-end latency and identical validity, memory use |

For local repair diagnostic compare from common saved working states, including failed states and plateau states from predefined sample, not just cherry-picked wins. Count destroy and setup time. End-to-end runs must include all preprocessing, graph construction, time estimator and final validation, not just repair kernel. Same budget means an alternative may spend all time on additional baseline search. Any trained policy uses only dev/training splits; freeze weights and code before held-out. Log unsuccessful hypotheses rather than deleting them. Stop a direction without practical signal; reserve time for strong fallback and robust integration.

## Metrics and decision rule

- Main metric: sum of official WA across tests; disclose per-instance complete-kit counts, W/T/L vs comparator, official tie runtime metric and exact aggregation after confirmation. Invalid/timeout tests use full 9e6 mm² penalty under strict scoring, not silently removed. Report validity %, timeout %, crashes, mean/median/quantiles elapsed time, max memory, CPU/core count. Provide occupancy only secondary, derived solely from certified complete sets.
- Quality/time curves: best certified n(t) and cumulative WA across synchronized checkpoints; if checking adds overhead account for it consistently. Quantify final vs anytime separately.
- Paired differences and uncertainty: instance-level ΔWA (mm²), Δn, confidence interval via bootstrap grouped by family when possible, both aggregate effect and distribution. No independent-treatment fiction from same instance multiple seeds. Do not rely only on % occupancy, because complete-kit jump varies with area and instances.
- Acceptance criterion decided before held-out: must be 100% valid in evaluated trials, within official time, practical aggregate gain on held-out vs strongest eligible baseline (or legitimately faster tie with no quality loss under rules), no catastrophic family regression. Choice of minimum practically meaningful effect to be frozen after baseline distribution is known and before held-out. User's primary aim contest score; paper claim not obligatory.
- Do not keep testing held-out to tune. If changed after external check, define new untouched holdout or label result exploratory. No false precision, hidden-test claims, or runtime guarantees from cloud CI.

## PC handoff deliverables

Local experiment and engineering phase begins **after** user opens on their PC; not required just because research is complete. Transfer Git clone with branch research/foundation-v0.2, all docs, old P0/P1 history, pinned source register and unresolved rule questions. Main implementation stays unchanged. Next real tasks: collect official checker + rules, run backend compatibility matrix, agree full architecture/technology choices using actual hardware, choose controlled baseline campaign, then implement the whole coherent design in modules on a separate branch. Do not implement many small unrelated changes before the architecture gate. UI/demo/report are separate from mathematical score and can be planned after core viability.
