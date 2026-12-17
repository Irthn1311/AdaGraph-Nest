# Blueprint triển khai sau thiết kế — không phải mã đã viết

## 1. Kiến trúc mã dự kiến
Cấu trúc modular monolith; tên và ngôn ngữ chưa chốt, mapping sang Rust/C++/Python phù hợp sau audit PC/backend/contest. Mã production native nếu có bằng chứng bottleneck; Python có thể harness/test/train. Không bắt buộc mixed language.
```text
AdaGraph-Nest/
  contracts/       canonical schema, geometry policy, capabilities, traces
  app/             official CLI, supervisor, output buffer, profiles
  geometry/        immutable shapes, exact predicates, spatial query, caches
  validation/      independent judge-facing verifier and fixture checks
  state/           target and immutable snapshots, archive, transactions
  candidates/      contact/NFP/cell samplers, pool revision
  patterns/        relative pose motifs, inventory, placement
  conflicts/       blocker map, lazy edge view, certified clique cover
  quota/           deficits, max-flow relaxation, matching support
  engines/
    construct/     D0
    pattern/       D1
    direct/        D2; external backend adapters isolated
    strip/         D3
    repair/        D4
    finite/        D5
    hybrid/        D6
  control/         static portfolio, adaptive policy, scheduler, resources
  bench/           runners, trace replay, workload manifests, metrics
  tests/           geometry, output, invariant, capability, budget
  devtools/        render layouts, inspect graph, compare run artifacts
  docs/            design, decisions, sources, compliance, experiment ledger
  third_party/     notices, licenses, lock/version, patches as allowed
```
No network judge path; bench/data/download tools separate; avoid adding datasets or precomputed answers to deploy. User PC is implementation/evaluation environment; no hardware assumption at design phase. Existing P0/P1 remain as historical branches/reference code, don't overwrite or implicitly mark production baseline.

## 2. Workstream dependency graph
```mermaid
flowchart TD
 W0[Contracts / checker policy] --> W1[Geometry + independent verifier]
 W0 --> W2[State / supervisor]
 W1 --> W3[Construction + patterns]
 W1 --> W4[External direct / strip adapters]
 W1 --> W5[Candidates / conflicts / quota]
 W2 --> W3
 W2 --> W4
 W5 --> W6[Repair / finite solver]
 W3 --> W6
 W4 --> W6
 W2 --> W7[Portfolio / controller / HPC]
 W6 --> W7
 W3 --> W8[Evaluation harness]
 W4 --> W8
 W5 --> W8
 W7 --> W8
 W8 --> W9[Product, demo, deployment]
```
W8 begins alongside W0 (harness scaffolding and reference fixtures), not wait until all engines complete. W1 exact geometry vs validator independence reviewed separately. Coding AI can parallelize distinct workstreams with contract versions, no overlap of file ownership, integration tests at merge. Fast AI development is reason to plan parallel architecture and measure actual effort, not reason to skip checker. This document does not launch agents or define deadline cuts. Build on actual PC once design is mature and user confirms. Dependency graph shows integration order, not forced long sequential bureaucracy.

## 3. Acceptance fixtures/contracts before full coding
| Test family | Expected evidence |
|---|---|
| Input schema | valid mix polygon/circle, ID/quantity/CCW limits, reject malformed |
| Rigid transform | circles, arbitrary rotation, near-degenerate polygon, long edges, mirror/scale fail, correct vertex order |
| Wall | exact touch accepted per policy; outside rejected, numeric near tolerance |
| Pair gap | just above/below g±ε, contained shapes, concave, crossing, circle-poly, tangent, parallel |
| Proxy safety | random/targeted pair vs robust reference, unknown fallback, angle cell proof |
| Quota/sets | q_i not equal, duplicates, partial/excess, deterministic trim, set completeness |
| Serialized bytes | after rounding verification binds actual payload, no stale digest commit |
| Graph | known conflict/compatible/unknown, stale revision, exact clique property; chain not clique |
| Flow | toy Hall deficit; full flow but cross-clique conflict; changing F increases deficits; no false prune via exhaustive tiny pool |
| Engine adapter | translate frames, rotations, circle handling, warmstart, stop, offline, reproducibility |
| Supervisor | child crash/hang, memory pressure, invalid proposals, verify timeout, no duplicate stdout, kill/reap |
| Policy | mask prevents illegal/late action; holdout family, features available before prediction |
| Integration | two strong independent standalone engines, then cross-state repair, same budget |
Fixture tests validate properties; tiny cases useful for correctness, not evidence value at competition scale.

## 4. Empirical plan (PC + official checker when available)
G0 Integrity audit: reproduce historical P0/P1 only if necessary to establish reference; validate independent checker parity against official examples/test protocol if available. Synthetic failures/edge cases. No scale study claim from G0.

G1 Engine screening: strong standalone direct / strip semantics-corrected, contact baseline, pattern builder. Quick actual-scale mixed geometry runs, representative family coverage and full endpoint; no forced long-duration sweep for each idea. Measure WA,n,elapsed, validity, memory, gap/rigid margins. Quick screen can be one seed or few budgets labeled exploratory. No user PC assumptions; calibrate real resource constraints.

G2 Mechanism probes using saved runtime snapshots: same F/target/P where appropriate; capacity raw/per-type/flow/exact; single release vs same release set/joint, P expanded as separate arm; direct warm start vs same engine extra time; cache/proxy parity. Include cost of graph/pool/feature generation. Match stage budgets, randomization/seeds; preserve traces. Near-feasible challenge k separately from build-from-b. Compare strength of snapshots from multiple engines.

G3 End-to-end: best fixed standalone, independent static portfolio, selective integrated without learning, adaptive policy. Match total wall, cores, memory, input set, engine versions. Heldout families/instances (no test leak); paired WA deltas and validity, win/tie/loss, per-family, actual elapsed (not time-to-best), full distribution and variance across seeds; report both mean and tails. Raw WA aggregation per official formula; within same instance k equivalence. Exclude nothing silently; declare timeout/invalid scoring policy. Exact weights/score final follow official checker.

G4 Robustness and judge parity: strict offline deployment, new shapes, max listed complexity, actual protocol and 120s, seed reproducibility, failure injection, resource soak, cross-hardware sanity; calibration of reserve, output bytes. Demonstrate independent checker and visualizer on unseen inputs. No claim actual judge victory until contest results.

Outcome thresholds set before validation holdout, not perfection at exploration. Tests in CI can catch regression/compile/schema, **not** prove solver industrial value. A small hosted benchmark cannot replace real PC and judge-like measurement. AI-generated code can accelerate implementation but performance claims must rest on independent external wall-clock/validity.

## 5. R0.5 concrete tasks
R0.5 is **algorithm design and mechanism specification**, not another indiscriminate survey and not a small code toy to choose architecture.
1. Geometry & canonicalization spec: robust predicates, pose transforms, safety/interval semantics, filters and proof boundaries; enumerate backends with adapter audit requirements.
2. Construction & pattern spec: candidate generation sequence, rotation/translation domain, quota-aware selection, pattern decomposition/inventory, boundary repair.
3. Global/direct & strip spec: choose candidate backend versions to audit, derive mapping from fixed-sheet kit objective to feasibility/knapsack/strip, warmstart/trim options, license/compliance; direct engine allowed as core.
4. Graph/quota/local exact spec: typed nodes/edges, clique construction, safe flow bound, release/reinsert transition, candidate cell expansion, finite MILP/CP or custom search. Specify complexity and counterexamples; derive not claim global optimum.
5. Policy/HPC spec: observation/action/eligibility/reward, scheduler, resource cap, profiling and possible learning; initial rule baseline and alternative.
6. Full solver pseudocode: integrate contracts, state lifecycle, stop/verify, standalone profiles, failure/recovery; map tests and workstreams to implementation.
7. Re-review R0.1 design and R0.3 prior-art registry vs final choices, write ADR update for new hypotheses. Deliver versioned R0.5 bundle with algorithm details and executable-style pseudocode, not promise evidence.
Next R0.6 independent adversarial review of semantics, integration, missed paths, novelty only as accurate attribution not criterion for removal. When moving to PC, code branches can be parallel and fast; decide build ordering and workload from dependencies and measured performance rather than assumed ordinary human speed.

## 6. Parallel contest workstream
Registration dossier can state problem, integrated solution, value, core mechanisms, current evidence level, plan and provenance; it must not state unvalidated 120s success or optimality. Capture necessary team details separately; no user identity invented. Clarify BTC ambiguities (official checker, invalid set treatment, input/output runner, resource limits, third-party full solver rules, what counts as newly developed final feature). Prepare a clean final repo per announced rules and separate documentation of preexisting work, AI use, notices. No automatic registration or publication. Do not delay R0.5 to wait for response or use registration deadline as technical scope argument.
