# 08 — System design và engineering contracts

## Architecture boundaries
| Module | Input | Output (contract) | Không được làm |
|---|---|---|---|
| ProblemIO | official JSON, rule spec | immutable Problem, units mm, validated shape/type | silently change geometry |
| Preprocess | original shapes | cached derived shape/area/hull/angle features | replace output originals |
| GeometryBackend | pose, candidate | collision/distance/outside query + uncertainty | false-negative safe rejection |
| StateStore | immutable problem + proposals | versioned valid incumbent, working pools | conflate incomplete/invalid with valid |
| TargetManager | LB, UB, history | target k and action eligibility | treat timeout as infeasible |
| Operators | snapshot, target, budget, rng | proposal, diag, actual cost | write submission |
| Router | features, arms, costs | select arm + per-action cap | rely on unverified model |
| Validator | original input, candidate/export | pass/fail + violations/counts | trust solver overlap proxy |
| Output | validated immutable candidate | atomic official JSON and minimal metadata | emit raw oversize |
| Telemetry | event | trace and benchmark logs | leak test answers across runs |

## Representation
TypeRecord {type_id, q, primitive_kind, original_vertices OR circle(center,r), area, symmetry hints, derived caches}. Instance copy {type_id, copy_id unique, pose(tx,ty,theta), active}. Pose R has determinant +1; use consistent center/anchor documented adapter; rotate around chosen origin then translate; output must reconstruct original vertices exactly within checker tolerance. All official inputs and exports use f64/double and reject NaN/Inf. Internal approximations permitted only with exact-ish independent validator (not call it mathematical exactness). If clockwise normalization/deleting duplicate points for internal computations, maintain original vertex order externally. Circle export follows spec, no polygon surrogate.

A layout includes id, parent id, target, copies, status (WORKING / CANDIDATE / VALID), geometry backend version, count vector, validation result, resource timestamp. A ValidLayout type constructible only by validator. Snapshot before destroy operations; transactional edits or copy-on-write. Cache keys include type, physical scale, angle (normalized), separation, backend/version; layout index keyed by instance copy and version; invalidate on move/rotate/remove. Do not cache feasibility across changed layouts unless all relevant dependencies tracked.

## Collision contract
- Broad phase: expanded AABB (conservative), dynamic uniform grid vs R-tree/BVH benchmark. For circle exact bbox from radius. If boxes far enough, skip; if uncertain, narrow.
- Narrow phase polygon/poly: segment intersections (including touching), containment, minimum segment distance; robust predicates for near-collinear/near touching. For disjoint polygons min boundary distance; if one contains another, distance of solid sets is zero. Circle/circle: dist(center)−r1−r2; circle/poly: center containment and distance to boundary versus radius + δ; inside polygon always violation for positive circle. For boundary C, polygon vertices inside imply full edges/polygon inside convex rectangle; circle center within C shrunk by r.
- δ=1mm interpiece. Margin used in search δ+ε_safe may reduce density; calibrate against checker, not choose an arbitrary single epsilon for all purposes. Distinguish geometric predicate epsilon, output rigid transform tolerance, search penalty threshold. Exact acceptance follows official rule. If solver inflates pieces δ/2 and deflates container δ/2, no-wall-gap adapter can expand container by appropriate amount and translate coordinates consistently; verify on synthetic cases and official checker. Do not silently add extra wall gap. If f32 adapter used, validate reconstructed f64 transforms and gap; escalate borderline to robust validation. Rust/Jagua and Python/GEOS are candidate technologies, not fixed decisions. Use outer approximations for conservative generation, never use simplified area for WA.

## Graph maintenance
Local graph views over same copy IDs. Build candidates near relevant pocket/hot region. Broad-phase blocker collection checks adjacency against actual current poses. Updates are incremental only if cache version equals snapshot; otherwise rebuild bounded graph. Memory cap via candidate cap per missing copy, degree pruning, lazily validated conflicts. A graph edge used as heuristic can omit beneficial candidate; validator must not omit necessary collision checks. State graph is not a GNN; learned score optional.

## Time and resources
Wall clock starts before parse/setup (provisional conservative until scoring known). One watchdog with monotonic clock. Child process limits <= global remaining−serialization/validation reserve; cooperative checks frequent, preempt hung process externally. Do not let a new worker started late consume whole remaining budget. Measure initialization, motif construction, search, IPC, validation/export. reserve tuned from observed p99 rather than hardcoding 5s; initial engineering target 115s soft search cutoff if official 120s, but validate that 5s is sufficient. If high validity cost, reserve more. Use early atomic write to temp file in same dir, fsync if appropriate then rename, no partial update; parent can kill child without losing last valid result. Verify read-back of output; if official runner accepts only end of run, conform. n=0 fallback only if allowed; if none valid report explicit failure, never fake n.

Single worker baseline first; multiworker only same resources and reported CPU. Each worker separate RNG/state, immutable shared type cache if safe. Central merger validates candidates, picks best n with deterministic tie ordering; track per-worker CPU counts so nested libraries don't oversubscribe. Do not depend on GPU/network at evaluation unless explicitly allowed. Platform Windows vs Linux to be profiled on target; pin toolchain and compile flags.

## Telemetry schema (draft)
run_id, input_sha, split, code_sha, dependency_lock, hardware_id, seed, workers, budget_ms, elapsed_ms, phase, state_id, target, valid_best_n, candidate_count (actual), deficit_count/area/type, geom_calls, graph_cost_ms, op_name, allowed_arms, op_budget_ms, op_duration_ms, result (VALID/INVALID/INCOMPLETE/TIMEOUT), violation_codes, committed_n, time_to_best_ms, WA_mm2, peak_rss. Record timeout fallback, environment provenance; do not write high-volume per-candidate logs by default (cost). JSONL trace separate from summary CSV.

## Repository shape proposal (not implementation)
```
docs/research/       # current foundation
src/problem/         # IO and rule specs
src/geometry/        # primitives, adapters, validation
src/solver/          # state, targets, operators
src/control/         # scheduler, policies
src/cli/             # official export, watchdog
tests/geometry/      # synthetic and regressions
bench/               # protocol, split manifests
results/             # summaries, provenance; no proprietary data
```
Do not restructure existing repo until integration inventory on user's PC. Existing Python reference baseline and local P1 handoff differ; migrate via adapter/interface, no blind copy.
