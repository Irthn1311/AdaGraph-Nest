# 03 — State, Target Transfer & Deadline Supervisor (normative)

## 1. Canonical data
All messages carry contract version, problem_digest (canonical original data, no shortcuts), geometry policy and region, action_id, base revision where applicable, engine/version/config, origin, seed. Pose encodes type index within immutable Problem, uid unique per instance snapshot, anchor x/y in physical mm, radians (circle theta=0); convert external frame before publish. Int type index independent from official string ID. Working layout immutable blob, digest over canonical encoding with stable field order, type indices, exact representable values and pose ordering (define encoding pin on PC); compare relevant fields/bytes when proof equality needed. Numeric equality for proof is canonical representation identity, no rounding to near neighbor. UID unique locally and stable across explicit delta lineage; same-type copies interchangeable, no forced identity in final. 
| Status | What it means |
|---|---|
| WORKING_PARTIAL | count partial, may geometry-valid in stated region |
| OVERSIZE | region strip, not necessarily invalid there; cannot be official incumbent |
| NEAR_FEASIBLE | may overlap/wall, violation vector proxies |
| COMPLETE_CANDIDATE | target counts or trim possible; still unverified |
| SCOPED_CERTIFICATE | finite/geometry/cut/bound proof only by issuer/scope |
| UNKNOWN / ERROR / UNSUPPORTED | nothing proven about feasibility |
| VERIFIED | only parent-accepted exact serialized bytes verified against checker model |
State stores region=sheet/strip/local, actual extents and geometry_status VALID_IN_REGION/INVALID_IN_REGION/UNKNOWN, count vector, target, deficit/surplus, violation features as estimates, source b_j/harvest b_H if relevant, timestamp. Do not assign n to overlapping counts. VerifiedBlob contains exact bytes, output sha256, problem_digest, checker model policy/version, n, WA interval and local verdict. No serialized placement mutation.
Delta = (base_snapshot_digest, base_revision, releases uid[], admissions pose[], result_snapshot_digest). Atomic apply to matching immutable parent; reject mismatched, missing release, duplicate uid, wrong digest/region/policy. Recompute counts. Self-contained stale snapshot may independently be checked, not direct delta merge. Derived indices/graphs/cache keyed by snapshot and policy; changes invalidate proof. If exact semantic equality verified, reuse static geometry-only cache, not dynamic blockers. Archive bounded bytes/count; retain feasible different topologies, near k, lower n with rescue potential, using heuristic diversity (not proof equivalence). Eviction can't drop parent incumbent; pending snapshots pin resources. Keep lineage and reasons. Reset per input.

## 2. TargetManager (quản lý đích)
b_j = verified lower bound before action j dispatch; b_H = best at harvest selection; b_C = best at actual commit. Log with monotonic timestamp; b_H unavailable earlier. Worker source may be lower than b_j and useful. For each F recalc d_i(k)=max(0,kq_i−counts), extras, region/violation. Action may choose k=b+1, jump toward sound U or heuristic U_est, alternate schedules, intermediate target rescue, same-target continuation. No target excluded by timeout. Bound global under judge policy only -> valid range. Stricter policy prune only that branch. If b=U certified stop search, still finalize.
Target reuse:
1. Choose state F with provenance, k_new, destination policy. Reverify clean if needed (stricter may reject). Convert IDs/region/frame/copy counts; charge.
2. Check capability flags read full output, initial full, initial partial, locked subset, checkpoint/true continuation, intermediate result. Independent flags; UNKNOWN false for routing unless probe, UNSUPPORTED logs. No infer freeze from supplied seed.
3. Transfer modes cold / same_k_restart_with_poses / true_continue / full_augmented / partial_init / locked / heuristic_import. Same target restart NOT continuation. Full init exactly kq_i and valid under backend initial-region policy; rejected overlap if required. D3 append valid one-kit then compress; D2 partial/warm only if supported; D6 native may fill missing copies overlapping tagged near.
4. Failure→cold/alternate, keep original. Receipt source/dest engine version, changed policy, new geometry validity, conversion cost, eligibility reason. No free preprocessing.
5. Re-evaluate latest b on arrival/commit; lower target useful archive not overwrite. Re-key finite evidence after changes.
Compare cold, same-target with poses, continuation, cross-target direct versus augmented. Match seed/time; charge prep including b for end-to-end comparison, distinguish conditioned snapshot probes. No assumption sharing helps.

## 3. Supervisor state machine
Clock monotonic, official invocation start t0 from runner/external wrapper; local clock may start later (charge startup via observed protocol/reserve). Nominal hard deadline T=t0+120s from supplied problem text; actual timing definition pending. Absolute action subdeadline, not new 120s/worker. CPU tokens aggregate across children, threads and BLAS/validator, RAM including archive/pending/IPC; release reservation only actual termination. One parent owns commit/output; child stdout captured.
Maintain pessimistic measured/estimated R_emit(bytes), R_reap(children,OS), R_verify(bytes,shape_count,near_threshold/queue), R_safety; reserve cleanup+emit+safety for current best. For larger verified blob recompute reserve; if not enough don't commit. p99 not worst-case guarantee. Reject oversized payload before allocation; bounded queue count/bytes, nonblocking/backpressure/drop with reasons. Verifier itself may run isolated supervised child with hard subdeadline to avoid hanging parent; token tied exact bytes.
Phases:
- INIT canonical parse, obtain verified empty if legal input; no workers before reserving parent.
- DISPATCH_OPEN may allocate work if wall/CPU/RAM plus handling fit; continue consuming events. Lease until reaped. No busy wait.
- DRAIN_VERIFY stop dispatch independently; receive and finish verification while remaining budgets fit. Cancel unfinished work by subdeadline; reject oversized results, avoid blocking.
- FINALIZE close intake, cancel/terminate/reap process tree via tested OS strategy; bounded, protected emit reserve. If cleanup exceeds reserve, record failure (external judge may kill); no implied time guarantee. Emit exact best bytes once, flush, exit. Runner monitors invocation and process group.
```text
solve(raw_input,T,caps):
  P=parse; best=verify(empty)
  if not valid input/empty: protocol_failure()
  archive=init; workers=[]; closed_dispatch=false
  while !finalize_due(T,best,workers):
    poll bounded nonblocking events (independent of dispatch permission)
    for event:
      if terminal: release only actual reaped resources
      if certificate: validate/store scope; global prune only with global proof
      if proposal: schema/version/length/provenance; archive immutable
        if eligible_to_verify(event,T,queue,reserves):
          Q=select_clean_subset_and_trim(event)
          raw=serialize_immutable(Q)
          submit bounded verify task
    for result in completed_verifications:
      if VALID and token_matches and result.n>best.n and finish_budget_ok(result):
          commit_once_on_parent(result.bytes,result.token)
          b_C=result.n; update target
      else log or feasible archive; best unchanged
    if certified_best_tight: close_dispatch=true; cancel unrelated search
    if !closed_dispatch and dispatch_possible(T,caps,reserves):
      obs=features_available_now; a=policy(mask(obs))
      if lease_ok: dispatch(a,absolute_subdeadline); log b_j
    else if no new action can fit before finalize: close_dispatch=true
    if no pending_events/verify/workers and !dispatch_possible: break
    bounded_wait(next_event_or_cutoff)
  close_dispatch(); close_accept(); stop_and_reap_bounded()
  emit_exact(best.bytes); flush_and_exit()
```
No claim code complete. Same parent path for fair baselines when possible; otherwise harness charges common invocation. Early stop certified tight bound or no useful eligible work; competition tie runtime means stopping itself calibrated. Output sink file/stdout pending protocol; bytes invariant.
 
## 4. IPC, failure & trace
contracts/INTERFACES.md specifies bounded framed messages, explicit byte length before allocation, checksum, version. JSON for reference optional, native binary may implement same semantics. Logs parent receipt times (worker clocks not directly subtract unless mapped); no PII. Failure: crash, hang, malformed/wrong shape, timeout, stale delta, unsupported, memory cap: reason + keep previous best, not mark target impossible. Cap result flood, rank verify queue by estimated gain/cost, not count all proposals as improvements. Real timing/resources cannot be satisfied by pseudocode; T13/T20/T22/T27/T28/T29 required.
