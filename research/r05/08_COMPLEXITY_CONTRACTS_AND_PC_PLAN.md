# 08 — Độ phức tạp, API và triển khai trên PC

## 1. Complexity ledger
Notation m≤30 types, N physical items in full layout, v_max≤256 vertices, M pool candidates, E known conflict edges, C cliques, D deficits, B beam width, H sampled angles, P motif count. N can be much larger than 40 because 40 is per kit. Circle analytic O(1) pair; polygon growth per vertices. Bounds conservative and conditional; average index speed unknown.
| Operation | Time / storage | Main bottleneck and candidate optimization |
|---|---|---|
| Canonical geometry | O(sum vertices); storage same, area/anchor | robust original, optional decomposition cost |
| pair exact poly-poly | O(v_i v_j) naive, O(v_i+v_j) local scratch | segment BVH/proxies with safe direction |
| pose transform | O(v_i); cache O(H v_i) per type | batch/SIMD, lazy exact key |
| layout validator | O(N² v_max²) worst, stream; pair skip via AABB | independent safe filter, near epsilon tail |
| candidate generate | O(M*N*v_max²) naive check plus generation/intersections | spatial index, on-demand NFP/cell, bounded stream |
| motif discovery | O(m² H*contacts*paircheck) first order, multi-shape exponential possibilities | relative rotation, Pareto cap, incremental |
| pattern lattice finite neighbor | bound as t≈(2R+g)/σ_min, O(t² P_members² paircheck) | bounded lattice and finite verification |
| construction beam | B states × insertions × candidate checks, O(B*N+pool) naive | shared immutable, bounded beam |
| strip 1D crop | O(N log N+Nm) time, O(N+m) | endpoint sweep, exact validation |
| conflict graph full | O(M² paircheck), O(M+E) sparse or O(M²) dense | lazy edges, block index |
| clique greedy | O(M²) pair queries worst, O(M+witnesses) | sampled plausible cliques with certified pair checks |
| flow network | V=m+C+2, A≤M+m+C; O(D*A) simple augment, generic O(V²A) Dinic | early stop D, no graph full if unnecessary |
| forced support checks | up to incidences O(M) additional flow solves | residual graph if profiling warrants |
| exact finite solve | worst O(2^M); memory solver dependent | quotas, lazy constraints, limited neighborhood |
| continuous move | O(N paircheck) worst per moved item; sparse incident updates average | broad phase, guided weights, batch |
| direct solver | upstream algorithm backend-dependent, no invented complexity | measure startup, per action, result quality |
| controller | rule O(num eligible actions + feature cost), learned inference backend-dependent | avoid compute expensive unused features |
| state archive | O(B*N*pose size+graph/cache) naive | persistent snapshots, bounded diversity |
Actual CPU, memory, overhead and n gain measure on PC. Complexity alone not decide module wins.
## 2. API specification (language-agnostic)
```text
Geometry.relation(p,q,policy) -> Relation{status,interval?,witness?,scope}
Geometry.inside(p,policy) -> Verdict
Candidate.generate(F,i,spec,B) -> stream Candidate{pose,blockers,source,revision,proof}
Motif.discover(types,agenda,B) -> Bank
Quota.deficits(F,k) -> int[m]
Clique.partition(P,proof_policy,B) -> Cover{disjoint groups,edge witnesses}
Capacity.check(F,P,k,cover,B) -> report{flow,D,deficient?,cut,scope,status}
Finite.solve(F,P,k,known_edges,B) -> event stream
Engine.run(context,stop,emit) -> status
State.transaction(base,release,admit) -> result{new_snapshot or failure}
Verify.bytes(problem,raw,policy) -> token or diagnostic
Policy.choose(observation,eligibility) -> action
Supervisor.reserve(action)/enforce/commit(blob)/closeout -> outcomes
```
Interface test: every certificate checks problem, revision or immutable geometry digest, policy, scope. All unknown states explicit. Flow report scope F/P; if timeout before maximum flow proven, observed v<D not deficiency proof! Need maxflow certified complete (cut capacity v) or sound upper bound. If v=D reached, necessary condition satisfied even before exhaustive max since upper D. Partial maxflow <D is UNKNOWN. Similarly MIP/CP status UNSAT with valid full constraints or relaxation required, timeout unknown. This corrects possible ambiguity in prose R0.4.
## 3. Parameter registry (no fabricated values)
| Param | Units/domain | Calibrate using |
|---|---|---|
| g_s=g+δ, δ≥0; δ_w≥0 | mm | serialized checker parity near gap/wall, loss vs slack |
| H, angle agenda/refine hθ | samples, radians | geometric coverage vs cost; bound ρ |
| M, clique attempts, graph cap | counts/bytes/time | peak RSS and useful candidate gain |
| RCL r or τ, beam B | counts/score | exploratory screening at judge-scale |
| release cap, ejection depth, neighborhood radius | counts/mm | matched same-target probes; include released deficits |
| τ_action, R_finish, startup reserves | seconds | external runtime p95/p99+stress, actual protocol/hardware |
| B_cpu, M_mem | cores/bytes | PC/contest runner constraints |
| score weights, bandit c, hazard intervals | normalized/unit-consistent | exploration train/cal, fixed before heldout |
| archive capacity | layouts/bytes | diversity gain vs memory |
| rng_seed | integer | predetermined seeds and independent streams |
All config versioned, reproducible. No test hash used for solver choices. Choose task scale from geometry and representative workload not tiny-only evidence. User can iterate fast with coding AI, no arbitrary scope/time reduction.
## 4. Workstreams after R0.6 approval
W0 contracts/input & official checker protocol; W1 independent verifier and exact geometry; W2 state/supervisor; W3 D0/D1; W4 direct and strip adapter capability probes; W5 candidate/graph/flow; W6 local/finite; W7 routing/HPC; W8 benchmark/harness; W9 product/demo. Parallelizable W1/W2/W4/W8 with contracts; W3/W5 can build against geometry interfaces/test doubles but cannot claim valid before real checker; W6 uses states; W7 integrates engines. Coding language/backend choice audit PC toolchains and actual performance. Keep separate implementation branches/file ownership, common contract version, atomic merges and smoke correctness. No premature microservices/network. Use pinned lockfiles, offline artifact, license/source registry. Preserve history and R0.4 charter; do not push private research to public unless authorized and rules clarified.
## 5. Acceptance plan: research stages
G0 correctness: schema, rigid fit, reflection/scale, circle, concavity, wall/gap near thresholds, serialization, graph/flow toy exact oracle, stale/rollback, native adapter transform/wall correction, supervisor crash/hang. Include shape extreme sizes and numerical challenge. Tiny tests prove narrow properties, not value.
G1 quick screen real-scale: strong direct, strip, contact, pattern standalone chosen versions; one/few controlled seeds on varied families of provided inputs plus synthetic representative concave/circle/mixed cases as permitted. Record source and no holdout tuning. Time all parse→exit; judge 120s and shorter screening budgets labeled separately. Outcome exploratory, decide strong core candidate, retain other profiles when promising, not arbitrary elimination. Official checker pending.
G2 causal probes matched snapshots: direct vs direct extra time and direct+repair; raw count/per-type/flow/full finite and greedy, same F/P/k; conditional expansion separate cost; single admission vs joint same release; motif+warmstart vs direct standalone same total time. Graph 2×2 construction/repair, shared vs independent. Save traces, no hindsight b. Measure n, WA, elapsed, time-to-first/best diagnostic, valid/invalid reasons, exact wall/gap min, CPU/RSS, cost stages.
G3 end-to-end validation: full fair budget same cores/memory/seed strategy; strongest eligible baseline and profiles. split by family/instance, no test leakage; paired WA differences aggregate official, win/tie/loss, valid fraction/timeouts, distribution per family, across controlled seeds and tail. For same WA only official runtime; actual score follow checker. Publish all failures and negative results. 
G4 judge-like soak: offline, resource limits, startup→exit, external official checker when available, extreme counts, repeatability, new geometries, failure injection and strict output. Measure real PC vs hosted CI not assume equivalence. Result readiness when actual correctness/performance verified, not only CI pass. 
## 6. Test fixtures with expected evidence
| ID | Fixture (illustrative) | Expected |
|---|---|---|
| T01 | translated/rotated triangle, concave, original list order; mirror/scaled variants | fit parity, invalid reflection/scale |
| T02 | circles tangent at gap, just above/below threshold | analytic distance, fit wall allowed |
| T03 | polygon inside polygon, crossed/collinear segments, circle center in notch | solid distance correct |
| T04 | proxy outer overlap but real disjoint; inner separated but real overlap | unknown correct, no false filter |
| T05 | cell center d0 and H near boundary ± bound | conservative prune vs sampled checks; no global completeness claim |
| T06 | 1D crop with closed interval shared endpoint and unequal q | max complete-kit in fixed range |
| T07 | motif transform and repeated lattice finite neighbors | memberwise exact, no required cluster in output |
| T08 | clique chain not clique; Hall deficient; full flow with cross conflict | scoped correctness |
| T09 | forced incidence support; aborted maxflow<D | no false prune; UNKNOWN partial |
| T10 | release two A to admit B, stale revision | recompute d, rollback/source archive |
| T11 | finite exhaustive tiny P vs full/lazy model and flow | no false scoped UNSAT; full flow not enough |
| T12 | backend circle/poly transform+margin and warm start status | capability flags actual |
| T13 | worker crash/hang, late verify, malformed result | previous bytes retained, deadline guard |
| T14 | adaptive policy unrun actions/early censor, masked action | proper labels, no violation |
No fixtures executed in R0.5; designed to be implemented and run later. 
