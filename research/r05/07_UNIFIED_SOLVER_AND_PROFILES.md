# 07 — AdaGraph-Nest end-to-end

## 1. Unified algorithm (design pseudocode)
System envelope X5 combines X1..X4 without requiring every component. The official input/output and supervisor are shared; each independent engine can win on its own. A proposal may be FEASIBLE_PARTIAL, OVERSIZE, NEAR_FEASIBLE, COMPLETE_CANDIDATE, SCOPED_CERTIFICATE, UNKNOWN, ERROR. Only independent validator creates VERIFIED blob. Any geometry certificate refers to policy and actual shape/pose digest, not engine status.
```text
SOLVE(input, invocation_deadline):
    T=start monotonic; supervisor = Budget(T,invocation_deadline,resources)
    C = canonicalize(input)
    best = certify(C, bytes({"placements":[]}))
    archive = WorkingArchive(); emit_init_trace(C metadata)
    U = certified_bounds_or_unknown(C); U_est = heuristic_area_density(C)
    bank = lazy PatternBank(C)
    state_manager = TargetManager(best.n,U,U_est)
    while supervisor.can_allocate_and_finish():
       consume worker events in bounded nonblocking loop:
          if proposal:
             P=canonicalize_adapter_pose(event)
             if invalid schema/capability: log + quarantine
             else:
                archive.accept_working(P, revision, source, status)
                if geometry-compatible subset can yield n>best.n
                   and supervisor.can_certify():
                   Q=select_trim_and_assign_sets(P)
                   raw=serialize(Q) # deterministic finite values, precision
                   v=INDEPENDENT_VERIFY(C,raw)
                   if v.valid and v.n>best.n:
                       commit exact raw+certificate atomically
                       state_manager.update(v.n)
                # same-n layouts may diversify archive; no need re-emit official
          if scoped certificate: store with projection key; never globalize
          if timeout/error: record and release resources; retain best
       if U certified and best.n==U:
          stop all search; break
       M=eligible_actions(C, archive,best,state_manager,supervisor,capabilities)
       if M empty: break or wait only bounded for outstanding events
       o=observe_available_features(...)
       a=policy.choose(o,M) # rule/static/adaptive
       if supervisor.reserve(a):
          dispatch immutable context + absolute subdeadline + seed
          # synchronous or process worker; no additional 120s per worker
       else mark unavailable
    cancel/kill/reap workers before final reserve expires
    write exact best.bytes once, flush, exit
```
Initial empty verify inexpensive but parse/initialization time still charged. If parser fails on malformed input, follow runner policy; don't claim known valid for malformed input. Best updated only when n improves; if candidate same n earlier/later, official elapsed applies whole run; retain topology as working. Final revalidation may use stored immutable token and digest; no unconditional repeated expensive check after deadline. If verifier itself failure, previous verified bytes unchanged. No assumption output streaming accepted. No source identity-based answer shortcuts. 
## 2. Engine event contract
```text
SearchContext = {
  problem_digest, immutable canonical types, geometry_policy,
  target_k, source_snapshot?, engine_capabilities, pool_spec?,
  absolute_deadline, cpu_tokens, memory_cap, rng_seed
}
SearchEvent = {
  engine/version, action_id, problem_digest, base_revision, provenance,
  kind, exact_or_proxy_scope, poses_or_certificate, counts?,
  metrics, reason_code, monotonic_timestamp
}
Engine.run(context, stop_token, emit) -> terminal status
```
If a stale result is a self-contained full snapshot, validate independently and admit archive; if delta of mutated layout, apply only to exact parent revision or reconstruct new state. No direct mutating global graph/cache. Work proposals can contain overlaps tagged, don't automatically trim invalid overlaps. For candidate promising n, verifier first requires geometry-valid selected subset; choose actual valid subset via retained selection or repair, not arbitrary dropping invalid set after checker. If working oversize, designated crop strategy produces distinct output proposal.
## 3. Example trace (illustrative not run)
Kit q=(2,1,1), no fixed test data. Suppose D0 returns verified n=5, layout F_A. D2 tries k=7 under its own subbudget; returns near-feasible with overlap. It is **not** incumbent. D3 independent returns strip with all 6-kit copies whose actual bounds overrun L. Crop gives partial counts (12,5,6); min=5. Archive F_B can rescue k=6 with deficits (0,1,0). D4 finds candidate B with blockers two A; after release counts (10,5,6) then admit B -> (10,6,6), d=(2,0,0), not finished. Generate two A placements, flow reports insufficient clique slots, expand angle/region or release differently. D5 obtains 2 mutually compatible A in finite P. Verify after exact serialization -> n=6 if actually geometry valid. Meanwhile D2 may find n=7, verified; archive n=6 retained for diversity but cannot overwrite best. If no verified n=7, output best n=6. This example explains state transfer/capacity, not predicted result.
## 4. Profiles and fair competition
| Profile | Default enabled modules (design variant) | Purpose |
|---|---|---|
| DIRECT | D2, target manager + verifier | Strong fixed-sheet standalone |
| STRIP | D3 (crop optional separate arm), common target+verifier | Independent strip |
| CONSTRUCT | D0, no graph/motif | Contact baseline |
| MOTIF | D0+D1 | Construction with patterns |
| LOCAL_FINITE | fixed same snapshot source + D4/D5 | Causal mechanism probe |
| PORTFOLIO | selected independent D0..D5, E0 fixed allocation | Max result under total budget, no transfer |
| INTEGRATED | selected D engines, state transfer, E1 rule | Assess integration benefit |
| ADAPTIVE | same selected engines, E2/E3 | Assess policy benefit |
| REFERENCE | extended/offline or exact tiny P oracle | Diagnostic, not matched judge speed |
Profiles feature flags separate graph in builder, graph repair, flow, pattern, local continuous compaction, learned policy, IPC share. No profile guaranteed best. If direct alone wins, adopt core and explore auxiliary selective action gated by evidence. If shape family heterogeneity, learned/rule route after heldout. If external library ineligible per rules, disable adapter and choose eligible alternative. 
## 5. State/archive protocol
Archive categories: best verified pinned; same-n alternatives; partial F/k with valid geometry and deficits; oversize strip; infeasible working target; motifs; trace. Rank within same k/status/origin; topology features and bounded diversity, cost; cap memory. Do not compare proxy score across state types. Old snapshot immutable; proposal transaction rollback on failure, retain best. P0/P1 historical signals inform hypotheses, no locked default. 
## 6. Interaction with product
CLI official solver offline separated from visualizer (show complete sets, geometry, gaps, WA, runtime source) and benchmark tool (saved logs/metrics). Demo may visualize policy chosen and layout evolution, but label whether exact verified or working; avoid fake metrics. Registration dossier should describe design/intended AI and methods, pilot limitations, feature development and third-party source disclosures; no unsupported "optimal" claim.
