# Contract agn.r07.v1 — logical ABI
Normative fields and invariants; reference transport may be framed JSON/NDJSON with bounded length, native binary implementation version pinned; official output ONLY problem placements JSON. Every field unit mm/rad/s/bytes explicit. Do not use float serialization as proof identity without pinned canonical encoding. For cross-process digest canonical form use versioned deterministic bytes, normalize decimal input exact value, preserve vertex order/type order, exact stable binary float bits for pose if chosen (normalize −0 only if canonical contract), NaN/inf disallowed. Digest full serialized canonical state and relevant policy; if digests equal but correctness sensitive compare canonical fields/bytes. Official output SHA-256 raw bytes (no canonicalization). 
| Type | Required logical fields |
|---|---|
| Problem | contract_version, source_sha256, problem_digest, L,W, type table (id string, quantity int, vertex list ordered OR radius int, original numeric values), a_kit interval |
| GeometryPolicy | policy_id/digest, g_search_mm, wall_mm, judge_g_mm, eps_mm, region bounds, precision/enclosure/geometry_version |
| Pose | uid string/integer canonical, type_index int, anchor_x_mm, anchor_y_mm, theta_rad finite (disk 0), provenance |
| Snapshot | problem_digest, policy_digest, revision, snapshot_digest, region, poses, count vector derived, geometry_status, target_k, deficits/surplus, source action, base digest optional |
| Candidate | pose, snapshot_digest, pool_version, exact wall/pair relation, blockers uid set + unresolved list, source, scores |
| CandidatePool | F_digest, P_digest, k, d, region, generation policy/limits, ordered candidates, complete_domain flag false unless proof |
| ConflictView | scope, pair relation (compatible/conflict/unknown); certificate/witness; unknown not absent conflict |
| Scope | problem/policy/version/F/P/k/d/partition/branch digests, numerical assumptions, proof kind/authority |
| TransferReceipt | source/dest profile/version, old/new target, frame/map/policy, mode, capability, input validity, reason, prep_ms, source/dest digest |
| SearchContext | immutable problem ref, action_id, target_k, source snapshot?, capability flags, cpu_tokens, mem_bytes, absolute monotonic deadline mapped by supervisor, rng seed, config_digest |
| Event | contract_version, problem_digest, action_id, engine/version, base revision?, event_kind, payload ref+bounds+sha256, timestamp, typed scope or snapshot, reason |
| VerifyResult | byte sha256, problem_digest, model policy/version, verdict VALID/INVALID/UNKNOWN, n only VALID, WA interval, diagnostic, exact blob ref |
| CommitRecord | parent monotonic timestamp, b_before,b_after, source action/event, byte sha256, verify token, reserve check |
| ActionTrace | b_j/b_H?/b_C? observed at appropriate event, state lineage, feature mask+propensity, resources, outcome/censor, cost, attribution |
| Capability | version/source/license, feature flags UNKNOWN/SUPPORTED/UNSUPPORTED, actual probe artifact, submission eligibility separate |
No worker can mint VERIFIED incumbent event. Tokens only independent verifier; single parent compares latest b and output reserve, commits exact bytes. Certificate scope may be weaker than judge: ID distinguishes claim. UNKNOWN is first-class. Target/default bound from 02. 
API logical:
```text
parse(raw)->Problem
geometry.relation(p,q,policy)->VerdictIntervalWitness
geometry.wall(p,policy)->Verdict
candidate.generate(F,i,agenda,B)->stream Candidate
motif.discover(problem,agenda,B)->Bank
state.apply(base,delta)->Snapshot|FAIL
target.deficits(snapshot,k)->CountVector
transfer.prepare(src,k,dstcap,ctx)->snapshot|reason, receipt
clique.partition(pool,ctx)->Partition(scope)
flow.check(scope)->SATURATED|CUT_UNSAT|UNKNOWN & witness
finite.solve(scope,ctx)->SAT|UNSAT|UNKNOWN
engine.run(context,stop,emit)->Terminal
verify.bytes(problem,raw,checkerModel,limit)->VerifyResult
policy.choose(obs,mask)->Action
supervisor.dispatch/actionlease/accept/commit/finalize
```
All boundary methods validate length/version/digests and ownership; full snapshots are independent candidates; deltas only exact parent; no hidden state across tests. Candidate/pool proofs only fixed F/P. Termination flags separate process reaped resource release. 
