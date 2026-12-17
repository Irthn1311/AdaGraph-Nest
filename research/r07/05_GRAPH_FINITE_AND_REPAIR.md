# 05 — Graph, Capacity & Finite Repair (D4/D5)

## 1. Three separate relations
For clean fixed F, pool P of individual type poses tagged by F, target k and policy. Candidate direct P0: wall valid and compatible all F. Candidate repair P_r: wall valid, exact blocker set B(p)⊆F, UNKNOWN separate; not direct until blockers released. Pair edge on P: certified conflict iff geometry gap violation. Known compatible and unknown distinct. Connected component != clique, no edge stored != compatible. Graph can be sparse/lazy; store witness/provenance, avoid all-pairs by safe broadphase. Certificate typed with problem/geometry policy/gap/wall/region/version, F pose digest, P exact ordered pose digest, k/d, clique partition digest, constraints/branch, issuer. If any change, rederive or prove extension valid (default re-key); no global deletion of poses. Exact old position equivalence defined type + canonical pose representation, not rounded cluster. 
Graph is relaxation representation for fixed finite candidate set, not geometric optimizer of all continuous poses. Scope certificates use full required inputs and safe unknown propagation. 
## 2. D4 local repair
Choose target F,k; deficits exclude overlapping status. Candidate B(p) union blockers across accepted admissions, count net release once per UID, recompute availability in newly changed F. Compare:
- zero blocker direct fill, least choices type (MRV) / simple greedy; may stall early, try alternative order;
- one net old position release, multi release branch r budget, ejection chains whose *intermediate* unload can exceed final net loss if policy allows (log both);
- single vs joint admission independent of number blockers (not synonymous).
```text
REPAIR(F,k,r,B):
  start clean F; choose deficient type & candidate admissions under immutable base
  proposed new poses pair checked; blockers union exact (UNKNOWN -> unresolved)
  release union transactionally to form F'; verify admissions against F' and each other
  update c,d and repeat insert/restore until complete / branch fail / budget
  for released old positions try reinstate same exact pose, alternatives, motif, D5 or D6
  if valid complete k and net removed old<=r under chosen reference: emit
  else archive valid partial / working tagged; rollback alternative branches
```
Net removal vs raw ejection count separate; r refers old optional poses absent after final, not total operations or number newly admitted. Count release surplus per contract; if exempt surplus choose fixed reference before comparison. A tentative branch may temporarily lower K to reach higher target. Accept worse working states by exploration metric, never lower incumbent. Compare deterministic direct, single, joint, same released neighborhood, random/greedy and extra time to original engine. Avoid cherry-picking only 017. 017 P1 both single/joint 13 retained 371/372, single can release up to 2 blockers; no proven 1-blocker superiority nor joint requirement.
 
## 3. Quota relaxation, clique partition & flow
For fixed clean F, if c_i(F)>kq_i, choose trim or use keep-or-replace; here exact deficits d_i≥0. Finite direct candidates P all individually wall+F compatible; partition into disjoint cliques C_l of pairwise certified conflict (singletons allowed). A selected set can use ≤1 per clique. Network s→type_i cap d_i, i→C_l cap1 if clique has eligible pose of type i, C_l→t cap1. Any actual completion can be mapped to integral flow D=sum d_i, so cut cap<D proves no completion within F/P/branch. Partial flow value <D without upper bound/cut <D is UNKNOWN. D saturated only necessary, may select mutually conflicting different cliques. No implication continuum impossible. D=0 check actual clean F & quotas; flow does not fix overlap. Construction cost O(M² pair queries) worst, do not force every input. Candidate counts/per-type available cliques baseline; only use flow when multiple types compete slots, enough predicted saving. Greedy partition arbitrary; more stringent valid partition may help; compare MRV direct branch and raw count checks. Hall deficient subset type count vs clique union an interpretable cut reason, not cause to drop rare type everywhere. 
Proof quality: pairwise conflict witnesses e.g. exact distance <g_s; shared point certificate only if each shape strictly less than g_s/2 from same point (triangle inequality, distance inf attained); equality alone not enough. If uncertain, leave independent clique/singleton. 
## 4. Residual support (SCC)
Given feasible integral saturating flow f of value D on fixed network, unused i→C arc can carry unit in some other saturating integral flow iff residual path C→i exists, making unit augmentation cycle with unused edge. Necessity: difference between another flow and f is circulation, decomposable cycles; sufficiency augment along simple residual cycle. Include source and sink in residual graph; source edges saturated, sink may connect unused clique via residual slack (T17). Used arcs already supported. SCC equivalence for unused arc (edge i→C exists; return path means same SCC). After maxflow, SCC O(V+A); compare brute forcing edge in tiny exact oracle. Support only in this relaxation/branch; unsupported incidences -> type candidates for that clique can be dropped **within same problem**; if new pool, branch, gap, movement, constraints change evidence expired. Full flow support does not prove geometric support across cliques. 
## 5. D5 finite model — simultaneous keep-or-replace
Model from R0.3 restored. Fixed clean core Fc compatible; optional old O (not fixed), new poses V union O (dedup exact type+geometry pose, preserve provenance). Every pose individually compatible Fc and wall (unknown handling in §6). Binary x_v:
    c_i(Fc)+sum_{v∈V_i} x_v = k q_i
    x_v+x_w ≤ 1 for known conflict pair
    sum_{v∈O} (1−x_v) ≤ r
Minimize number of optional old positions absent r at fixed k; optional count change vs old extra policy defined ahead; if need maximize k variable with equality and capacity. One variable per exact old position, even reintroduced as new; UID of identical copies not a fake constraint. If multiple physically identical old poses from overlapping source, first select a clean reference and specify reference counting, don't dedup distinct originally overlapping instances as if clean. Pose representation vs exact geometric symmetries documented; heuristic epsilon dedup disallowed in proof. Fc may not contain surplus beyond kq_i; choose it or allow surplus variables.
No requirement to fix R before solve; letting solver retain or move simultaneously avoids lost candidate interactions. Generate V from current F, including poses blocked only by O, allow conflicts among O/new per constraints. Edges to Fc explicit proof or relaxation, never assume unknown compatible for final. Mixed continuous refinement generates new P -> new scope. Flow can relax keep-or-replace on V and deficits from Fc, omitting r; UNSAT of relaxation implies UNSAT subproblem, full flow not sufficient. D5 can run without flow or graph materialization if lazy pair oracle.
## 6. Finite solve exactness & lazy conflicts
Tri-state SAT (actual checked feasible assignment), UNSAT (proof over exact finite constraint set or relaxation), UNKNOWN (budget/undecided). Branch-and-bound chooses rare type/MRV, binary vars, counts, used conflict constraints, net release min. Quota insufficient raw bound → safe prune; optional clique/flow cut; unsupported incidence only fixed scoped. For lazy constraint generation, solve relaxation with only certified conflicts. If UNSAT proven, true model infeasible in P *including* unknown conflict edges; if feasible assignment check all selected poses (wall/Fc/pairs), add valid conflict constraints for failure, retry. If unknown relation unresolved, candidate not SAT; may retain UNKNOWN. Removing unresolved poses narrows P; UNSAT only that restricted set, not original P. Two child branches partition parent; SAT one child yields SAT; both UNSAT with proofs yield UNSAT; otherwise UNKNOWN unless another child SAT. MILP/CP status needs actual exact constraint/solver proof semantics incl float tolerances; do not trust string "infeasible" absent configured validated certificate. Enumeration worst O(2^M), branch-and-bound budget, exact tiny controls.
```text
FINITE(Fc,P,k,r,ctx):
  scope=make_scope(Fc,P,k,r,policy,partition,branch)
  if proven arithmetic/cut upper bound<D: return UNSAT(scope,witness)
  solve known constraints / branch on rare type
  on selected assignment:
     validate quota + r + wall + Fc + pair
     if all proven compatible: emit SAT proposal(scope) // still independent byte verify
     if certified conflict: add scoped lazy edge/cut; continue
     if unknown: try robust refinement; otherwise UNKNOWN
  if exhaustive/proof UNSAT for relaxation (scope): return UNSAT
  else return UNKNOWN
```
When flow says P_old lacks slots, expand angle/region/type/new release to P_new and explicitly log identity change before D5 succeeds. No contradictory same-scope proof.
## 7. Geometric rigid-block witness
For fixed stored rigid whole layout, if two points distance² > L'^2+W'^2 for expanded sheet, no common rigid transform fits. Multiple disjoint piece-pairs of such witnesses imply at least matching size old positions must leave rigid block (each edge requires one endpoint removed). Shared vertices count once, matching lower bound not exact min vertex cover. Only use for fixed raw domain and chosen rigid block assumption; no claim global r bound for different source or independent motions. R06 confirmed 34 raws; min witness excess 11.64 mm, not actual diameter. Cheap witness search (direction extrema, candidate pair) vs crop directly; don't mandatory construct complete conflict graph.
## 8. Walkthrough (invented, not run)
q=(2A,1B,1C), b=5 verified. D3 source target6 crop counts (12,5,6), K=5, deficit B=1. D4 propose B requiring removal of two A: after release (10,5,6), then add B (10,6,6), deficit A=2. Set P_old insufficient by valid cut; expand A orientations/new region (P_new digest), D5 finds two compatible A, now (12,6,6), if new layout valid and serialized verified, k=6. Simultaneous D5 may instead keep one old A and choose different B; compare final net old loss, not number ejection calls. If D2 k=7 validated before k=6 arrives, archive k=6, best=7. If D5 timeout, no global infeasibility. 
