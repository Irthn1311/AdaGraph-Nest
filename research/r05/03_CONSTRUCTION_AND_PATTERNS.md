# 03 — Construction Engine D0/D1 và mẫu ghép

## 1. D0 — quota-conditioned contact builder
Build feasible partial F with inventory. Target mode k: d_i=max(0,kq_i−c_i(F)); choose type with d_i>0. Anytime mode grow k as completed target reached; optionally seed k from U_est. Do not force each set spatially adjacent. Surplus useful only for future k; final trim.
For each exact locally feasible candidate p, feature vector:
- bounding extent along strip/filled envelope growth Δspan(p), x,y;
- scarcity of remaining types (number/diversity of candidate regions, not independent count certificate);
- contact gain / neighbor fit, estimated free area fragmentation, quota pressure;
- candidate cost, distance to boundaries, risk of destroying a scarce pocket.
Normalize per instance (length by L/W; area by A_kit or LW; counts by quota). Score to minimize:
    s(p)=w_span Δspan/L + w_y y/W − w_contact C_norm + w_frag Δfrag + w_scarce opportunity_loss.
Opportunity_loss estimated from sample of remaining types' candidates blocked by p, weighted by d_i. Cheap feature baseline first. Contact length computed on nearby boundaries in tolerant gap band; proxy feature not constraint. Profiles bottom-left, best-fit, slot-preserving, randomized GRASP. Type priority e.g. max rank f_i=α*d_i/(c_i+d_i+1)+β*shape_difficulty+γ/(1+candidate_count_i); shape difficulty area, elongation, concavity, anchor domain; masked rank; if no candidates, try other types or expand, not target impossible.

```text
CONSTRUCT(F0,k,policy,budget):
  F=F0
  while remaining_budget and D(F,k)>0:
    I=types d_i>0; rank via policy
    for i in I until valid promising p found:
       P=GENERATE(F,i,{direct,budget share})
       choose p by score / restricted candidate list (RCL)
       if exists verified-local p: insert; revision/count update; emit; break
    if no insertion:
       if can expand candidate angles/regions: expand
       else return partial F, STALLED (not infeasible)
  return F with candidate complete output if D=0
```
RCL choose among top r or score within threshold τ of min, RNG seed explicit. Multistart vary sorting: area, long dimension, concavity, rare quantity, randomized order, type-first plan. Beam retains B partial states by comparable (target, deficits, extent, topology), preserve diversity; O(B*N) naive memory, persistent snapshots reduce copies. Every improvement eligible for trim+verify if time allows. D0 independent comparator can omit graph/learned features; P0 prototype not assumed production baseline.

## 2. Pattern representation
Pattern π=(M_π, {relative pose p_l}, h_π, envelope, metadata). M_π inventory vector, h_π reference anchor. Must locally verify all members pair gap, rigid; not wall yet. Whole placement transform T applied to all member poses, common added θ; cannot mirror. Members separate physical UID, grouping soft; can split later. No obligation all members if quota changed.
Scores: density_π=ΣA_l/area(envelope), waste=envelope area−ΣA_l, complementarity normalized improvement vs independent bboxes, supply_π=min_{i:M_i>0} floor(d_i/M_i). Density is rank only; convex hull envelope useful but not exact packing constraint. Pattern supply zero in current deficits => ineligible for intact insert; split or future surplus. Single-shape pattern fallback.

## 3. Motif discovery
Pair (i,j) orientations θ_i,θ_j (fix θ_i=0 for relative rotation symmetry before global placement). Generate j relative to i via C-space boundary contacts/angle alignments, concave pockets, local descent. Exact gap; evaluate envelope, projected span, exposed boundary and potential repetition. Keep Pareto set across shape/angle, same-type motifs (quantity across kits may allow). Deduplicate exact or heuristic clusters, no hard equivalence claimed. Multi-shape motifs expand pair by generator against local members + inventory. Adaptive motif/candidate cap by time/memory; m(m+1)/2 pairs × orientations × contacts. Cache geometry/policy, not test identity.
```text
DISCOVER(types,k,agenda,budget):
  seed singles
  for selected (i,j), relative-angle tuple, contact t:
    if pair exact-valid: form π; score; Pareto insert
  for promising π and type h:
    if inventory useful and valid insertion:
       add member, revalidate internal pairs, retain diverse
  return bounded bank
```
Inventory planning select integer y_π such that Σπ M_iπ*y_π≤d_i; small knapsack/ILP or greedy ratio expected span/yield/deficits. Not guarantee patterns pack. Row plans span multiple kits. Envelope as rigid object conservative, may lose concavities; use member-wise collision when higher quality. Re-plan after failed insert or changed deficit.

## 4. Repeated/periodic structure
For motif π, translations u,v form lattice. Repeat at h+a u+b v, a,b integer. Infinite lattice check with nondegenerate u,v: if shifted motif bbox cannot collide within gap, safe; let R upper radius of motif from anchor, conflict offset norm≤2R+g_s. Enumerate integer z=(a,b) with ||[u v]z||≤2R+g_s; σ_min([u v])>0 implies ||z||≤(2R+g_s)/σ_min (conservative rounding). Test member pairs across shifts excluding zero self. Near-collinear lattice huge enumeration: reject infinite motif heuristic or test selected finite copies only. Checking arbitrary subset neighbors not proof. Row-only repetition analogous 1D. Boundary trim motif members doesn't create collision; verify sheet/count. Search u,v or row offset; no global tiling claim. Motifs may reduce search overhead on repeats, not necessarily increase n heterogeneous kits.

## 5. D1 — Pattern builder
```text
PATTERN_CONSTRUCT(F,k,bank,budget):
  while D>0:
    rank motifs by supply,density,estimated opportunity loss,cost
    propose anchor/orientation via envelope + hints
    for pπ: exact each member vs F and each other; ensure inventory
       if valid: insert transactionally; update d; break
       if envelope blocked but members may fit: member-wise check
    if no promising motif:
       fall back to single candidate/contact; split selected motifs
       if no progress: expand pool, return partial
  return F
```
Pattern → Global optional seed; not force preserve group. Pattern → Repair release individual even if motif breaks, reinsertion restores deficits. Repair may produce motif, cache locally valid. Pattern → Quota flow: individual poses; multi-member motif is hyperedge not simple graph node unless variables/linking constraints explicit, not count motif as single type. Finite solver optionally pattern y with inventory and linking, basic pool individual poses.
Compare D0 vs D1 same total budget including discovery, same initial F, verifier; n,time-to-first, final n, topology and downstream repair. Verify transform, lattice neighbor proof, inventory. No motif precomputed layout keyed by test; law check for any offline generic models. D0 remains possible strongest.
