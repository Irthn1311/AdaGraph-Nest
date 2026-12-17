# 05 — Graph & Quota-Capacity; Local Search D4 / Finite Solver D5

## 1. Graph semantics
Three data structures, not one interchangeable graph:
- Static type graph G_T nodes types, edges complementarity, compatible motif/relative angle score, not conflict validity.
- Blocker bipartite map current candidate pose p→placed instance UID in F whose geometry conflicts (including appropriate policy and revision). B(p) is set of blockers; UNKNOWN tracked separately, cannot exclude unknown as cleared. Wall-invalid can never be fixed by removing blockers without moving candidate.
- Finite candidate conflict graph G=(P,E) at fixed retained layout F, target k. Each vertex p is physical hypothetical placement of type i. P finite, each p wall-valid and exact nonconflicting with F under declared search policy. True edge iff pair dist violates gap policy (or duplicate physical identity constraint); geometry conflict graph independent of old set_id. Pair state UNKNOWN, verified conflict, verified compatible. Need full exact status for full finite solve or lazy verification. Do not use graph connected components as cliques.

Layout snapshot revision / digest; candidate pose UID, type, canonical pose, source, proof/witness; graph key problem+F+P+policy. After releasing/moving shape, query exact again or sound update of affected edges/filter. Static pair relation unchanged only if poses and policy unchanged, independent of F; membership in pool may change. Avoid storing N×M dense blocker if memory high; lazy query.

## 2. Quota matching relaxation — formal statement
d_i=max(0,kq_i−c_i(F)), D=Σ d_i. Need choose compatible subset with exactly d_i per type (surplus trim harmless). Partition P into disjoint cliques C_1..C_s, each clique every pair proved mutually incompatible under scope. Singleton allowed; cover may not be minimal. Build flow network s→type i cap d_i; i→C_j cap 1 if any p of type i in C_j; C_j→t cap1. Every feasible completion for F using P maps to integral flow value D because at most one per clique. Therefore certified maximum flow v<D ⇒ no completion for fixed F and P, within that policy and same constraints. If interrupted current flow v<D without optimality/cut certificate: UNKNOWN, not deficiency. If v=D, only necessary condition; cross-clique conflicts ignored. Proof does not assume geometry convex or complete pool. If using stricter g_s>g or narrower wall, certificate only under stricter policy (can't assert official infeasible). Unknown pair never used to create certified clique. 
Cost: m types, C cliques, arcs ≤m*C+ m+C (actual ≤|P|+m+C from incidence). Dinic generic upper O(V²E) (worst-case; implementation performance measured), unit clique sinks useful; simple augmenting path O(D*E) given integer unit flow augmentation (may add ≥1, total D); compare overhead. D bounded by missing target copies, potentially large; early stop at D. Finite upper kit capacity variant binary search on target k only for same F/P/clique under monotone demands; flow deficiency not global upper k over all layouts.

Construct disjoint cliques:
```text
CLIQUE_PARTITION(P):
  order candidates by conflict-degree hints or dense pockets
  for p:
    for C among bounded plausible cliques:
      if all pair(p,q) certified CONFLICT for q in C:
        add p; break
    else singleton {p}
  return disjoint partition, edge witness references
```
Worst O(M²) pair tests (bounded attempt policy reduces work but likely weaker bound). Alternative clique from common point strictly inside radius-(g_s/2) expansion of each solid => pair separation <g_s (strict intersection interiors may overlap yet point inside ensures positive overlap of expansions; for closed solids distance condition needs robust margin). Must prove membership exactly and strictness, never treat shared approximate pocket/connected component as clique. Partition quality vs time trade; compare simple per-type capacity and raw candidate count. Multiple partitions: each yields necessary bound independently, take any sound deficiency or min flow capacities, not sum across overlapping partitions. No proof through grouping by region alone.

## 3. Deficiency and support
Min cut provides group of types with collective shortage. Equivalent capacitated Hall condition for type set T, Σ_{i∈T}d_i≤|N(T)| (ignoring zero demands), type/clique incidence; flow cut can produce witness using reachable type nodes in residual, recompute witness cardinality and digest before exposing. A cut is not a precise location of physical blocker. Use feature deficit fraction (D-v)/max(1,D), zero-case D=0 immediate completion, type shortage diversity. Expand candidate generation for cut types in different regions/angles, not merely more duplicates in same clique.
Conditional edge support: for incidence (i,C) with d_i>0 force one unit, remove C from residual network, reduce d_i by1; run max-flow for D−1. If residual deficiency certified, no completion with that assignment **in current clique relaxation**. Therefore remove candidates of type i within C only in this fixed P/F branch if safe. Full flow supports edge only conditional in relaxation, not guaranteed exact graph feasible. More efficient residual augmenting paths/Regin-style filtering possible; initial force-and-test correct and expensive O(M*flow) worst. Do not globally delete type/pose; if partition/F/P grows revisit. Only relevant when full flow found and graph cost justified.
Examples (synthetic):
- q=(2,1,1), k=3, F counts=(5,2,3) => d=(1,1,0). P has a1,a2,b1 all in one verified clique. flow=1<2; fixed pool fails despite each type individually candidates.
- Add b2 in C2 distinct. flow=2, but if b2 conflicts with a1,a2 across cliques, exact feasible still none. No false guarantee.
- If release one additional A from F, c_A=4, d_A=2. Original D=2 becomes D=3, so release increased capacity? Not automatically. Need reinsert A as well. Count all released and admitted.
- Conditional support: d_A=d_B=1; C1={a1,b1} clique; C2={a2} singleton. Force A→C1 => B cannot C2, residual 0<1, so drop a1 in this branch. A→C2/B→C1 only relaxed matching; check pair a2,b1.

## 4. Finite exact solve
Pool already in-wall, nonconflict F. Binary x_p, choose exactly d_i:
    Σ_{p:type i}x_p = d_i each i,
    x_p+x_q≤1 for every true conflict edge,
    optionally Σ_{p∈C}x_p≤1 (certified clique),
    maximize optional pose preferences (not official score for fixed k), or feasibility.
For variable target z ≥0, Σ_{p:i}x_p+c_i(F)≥q_i z; surplus trim after. F fixed, objective monotone. Candidate variables represent potential copies with unlimited interchangeable physical instantiation, no reuse UID; duplicate same pose conflict by distance. Additional physical-id constraint only if using designated instance; avoid artificial restriction of type interchangeable. Pattern variable optional explicit member linking (not part basic exact model).
Backends MILP/CP-SAT or custom branch-and-bound (B&B), actual chosen version eligibility. Binary model no nonlinear poses; R0.5 exact **only** within fixed finite P and policy.
- Full graph: exact true conflict edges; avoid building if huge; unknown can't be declared exact graph.
- Lazy approach: start with subset of proven edges and quotas (relaxation). Solve. If infeasible certified, full model also infeasible (assuming no false restrictions). If feasible candidate set, check every selected pair and against F, add proven violating edges, repeat. If all compatible -> valid geometry candidate output. If verify unknown due numeric, return UNKNOWN or conservative branch reject tagged narrower; don't add unproven edges and claim exact. Finite repeated conflict insertion guarantees termination only unlimited resources/complete solver and proofs.
- If timeout/unknown, preserve feasible proposals, no global claim. Infeasible oracle on tiny P via brute force (true all pairs), compare full/lazy/flow. 
Custom B&B:
```text
SOLVE(P,d,chosen):
   if D=0: verify selected and F; return result
   if any type count<d_i: return scoped UNSAT
   optionally if certified flow<D: return scoped UNSAT
   choose i with d_i>0 minimizing estimated support/need (MRV)
   choose next candidate p of i by rank
   branch include p: d_i−=1; remove p and conflicting vertices; recurse
   branch exclude p: remove p; recurse
   stop on first verified solution or budget
```
For include, any UNKNOWN adjacency must check or defer to terminal verify; if unresolved, cannot conclude UNSAT exact. Choose order no double-count duplicates; memo only with exact F/P/d/chosen constraints, not arbitrary summary. B&B worst 2^M; quota, clique, symmetry/ordering, limited neighborhood help. Flow cost accounted per node; call only when benefit vs simple forward-check. Retain direct MILP/CP as strong baseline.
## 5. D4 release/reinsert (ejection, LNS)
Input valid F0 (partial or verified source layout), k, search budget. If near-feasible source overlap/outside, construct retained valid subset F0 by selecting conflict-free set/in-wall, maintain removed inventory deficits (no need force same instance, type quota). Preserve best working archive separately. 
For missing i, generate wall-valid candidates p with blocker sets B(p). Define:
    d'_i=max(0,kq_i−c_i(F0)+count_i(R)−count_i(A))
where R released, A admitted. Score release transaction based on |R|, type-specific deficit changes, scarcity/capacity of after-release pool, neighborhood span and estimated reinsert cost; surplus deletion may be cheap quota but topology matters. Use graph features, random-region release, simple greedy and exact finite as competitors.
```text
REPAIR(F0,k,B):
  direct INSERT candidates first (bounded action)
  enumerate release agenda:
    a) one admission p, R=B(p), possibly multiple blockers
    b) ejection chain: recursively admit p, release its blockers (bounded depth)
    c) joint admissions A: compatible candidates; R=union blockers
    d) pocket / geometric region destroy incl random or scarcity-based
  for transaction R,A within resources:
    F=F0−R; recompute exact blockers and d
    if A not valid relative to F or internally: continue
    F1=F∪A; d'=deficits(F1,k); generate P for ALL deficits
    compare greedy sequential, forward-check, flow-guided expanded P, finite solve,
      or continuous local refinement (may move retained pieces -> new revision/scope)
    if valid result improves/eligible topology: emit for independent certification
    else rollback F0; use reason to choose next region/pool/engine
  return best working alternatives and verified proposals
```
In ejection chain keep bounded visited keys (pose/type/revision) and depth/cost; avoid cycling. Cannot release F0 in-place; revision new snapshot. Admission A may include members of broken motif. Multiple new candidates compatibility checked. Scope action lengths independent of number blockers—P1 single admission could release multiple; isolate same R/F when comparing sequential vs joint. If D'=0 after admission trim/verify; if D'>0 and flow fails, expand candidates or change R not terminate global. If pool geometry coverage limited, strong direct/continuous backend as ruin-and-recreate if supports locking F; otherwise use independent rerun/workspace subset with clear semantics.
## 6. Causal controls
At same F/k, compare no repair vs extra direct/backend time; compare same released R and same P for greedy/flow/MIP. To test guided candidate expansion, share initial P, account generation cost, compare random/type scarcity/cut. D5 standalone possible full global finite pool if resource permits; not relegated by default to local. Graph in construction opportunity features separate from repair. Use 2×2 graph on/off construction and repair, equal total resources. Don't claim gain due graph if it only gets more candidate generation/seconds. Full candidate pool infeasible not proof continuous. 
