# T01–T30: deterministic test specifications, no solver runs
Use two policies explicitly: search strict (g=1, wall=0) and checker model (g_j=1−eps, expanded wall±eps). Record tri-state unknown vs invalid, exact expected cases away from threshold; for borderline official double parity pending. Tests on small fixtures establish narrow logic, not performance. Structured illustrative cases in tiny_cases.json are test inputs for later oracle, not executed solver results. Implement real official JSON fixture cases in PC tests using dimensions defined by task; reduced toy containers marked unit geometry not official.
| ID | Fixture | Expected oracle / scope |
|---|---|---|
| T01 | asymmetric CCW triangle raw nonzero anchor; copy rot 90+d; mirror/scale 10% | fit original rotation accepted; far mirror/scale residual exceeds eps; same order mandatory |
| T02 | circles r=1 centers (1,1),(4,1): gap1; centers separation 3±2eps; wall at x=1 | strict equality allowed, below strict fails; below judge by eps fails math model; exact circle not poly |
| T03 | concave U, disk in valid notch; polygon inside polygon, touching & crossing segments | solid gap0 for overlap/containment, notch may pass |
| T04 | outer hull overlap but actual separated, inner proxy far despite true collision | UNKNOWN from invalid inference; fall through exact |
| T05 | two cell radii, angle near wrap 359°/1°, d interval ±H | shortest angular displacement; lower≥g all pass, upper<g all fail, else UNKNOWN |
| T06 | intervals [0,2],[2,4] of types A/B q=(1,1) | max K=1 at closed shared endpoint a=2; starts before end removal |
| T07 | rotate/asymmetric soft motif then split; lattice u=(4,0),v=(0,4), dots radius1 gap1 | internal & repeated distance=2>1 for neighbors; same type quota exact, no adjacency enforced |
| T08 | graph path A-B-C conflicts (A-C compatible); two types share one clique; cross-clique conflict | path not one clique; cut capacity1<D=2; saturated flow not sufficiency with conflict across singleton cliques |
| T09 | maxflow aborted <D with no cut proof; forced incidence compare | UNKNOWN partial; force oracle support equals SCC in same relaxation |
| T10 | q=(2,1,1), counts (12,5,6); release two A and add B =>(10,6,6) | d=(2,0,0) at k6, not complete; wrong stale delta rejected |
| T11 | finite toy P enumerate all subsets, compare D5 known/lazy edges | no false UNSAT/SAT; exact complete enumeration only finite |
| T12 | actual backend pin; rotated triangle nonzero anchor & circ, strip margins left/right, mirror, degrees | actual shape/world mapping + μ measured; capabilities separate not inferred |
| T13 | worker hang/crash, late malformed event, verifier timeout | last verified blob unchanged, actual process cleanup tested; report deadline failures |
| T14 | unrun arm & censored timeout, invalid mask candidate | not label unrun as failure; survival censor, mask prevents dispatch |
| T15 | U-shaped polygon notch inner x=4..8, disk r1 center x=6,y=7, gap1 | centerline valid strict; shift .01 fails; interior closed offset may contain equality locus. U coords in tiny cases |
| T16 | oversized pair witness edges {a-b,a-c} vs {a-b,c-d} | disjoint-edge matching lower bound 1 then 2 on fixed rigid block; no global pose movement bound |
| T17 | one type needs1, two clique slots, one unused | saturated flow on first; other supported via t reverse path; SCC includes sink |
| T18 | finite branch UNSAT+UNKNOWN; then pool expanded adding feasible type candidate | parent UNKNOWN; P_new certificate digest changed, old doesn't prune |
| T19 | optional old O={a,b}, new pool includes exact same a and c; r=1 | dedup a, keep a+new c loses b once; deleting surplus counts unless reference defined otherwise |
| T20 | stop dispatch but verify still fits; late n=6 then n=7 vs reverse; bigger blob no emit reserve | accept k timely; monotonic n; large valid blob not committed if final reserve fails |
| T21 | backend full-init requires exactly (b+1)q_i; supply b; append bundle, then stricter gap | reject missing, recheck after append/config, not infer locks or continuation |
| T22 | d=0 but overlapping vs clean; stale b_j before newer b_C | no overlap best, archive clean lower, recompute against current parent |
| T23 | duplicate JSON keys, booleans as numeric, NaN/Infinity, invalid piece string, missing center | strict parse rejects; output schema separately official behavior tested |
| T24 | wrong quota or wrong set_id type, non-contiguous positive IDs | wrong quota/type fail; own writer contiguous, do not assume non-contiguous is invalid official |
| T25 | poly raw rounded slightly, fitted residual passes; pair near threshold | evaluate fitted geometry not rounded nodes, UNKNOWN close arithmetic, compare judge |
| T26 | nearly symmetric/thin polygon under reflection, exact source CCW | generation rigid only; if fit residual≤eps cannot claim mirror classifier; official parity model |
| T27 | large worker output length over cap, queue burst, pending verify | reject before allocate, bounded queue, charge resource; parent still can output |
| T28 | worker sends stale full snapshot and stale delta; digest mismatch | stale full reverify independent; delta reject. Token only matching raw bytes |
| T29 | child forks/threads, cancellation cleanup; process invocation includes startup | CPU/RAM measure aggregate, release lease after real termination; test actual OS hard timeout |
| T30 | shared-point clique witness exactly g/2 vs strictly less, unknown pair | strict triangle inequality yields conflict, equal not sufficient; no unknown clique proof |
 
Additional real integration probes: two 2999.5×1500 rectangles side by side separated exactly 1 on sheet (sum width 6000), valid strict margin0 and g1; positive wall/gap slack can exclude this, must not conclude global infeasible. Circles exact wall and mixed shape, convex and highly concave inputs; synthetic counts/areas spanning U but feasible shapes. T12 checks correct backend combination, not assumed available. Full invocation external judge harness with actual protocol. 
## Tiny finite oracle plan
For at most 10–16 poses enumerate every subset, check quota equalities, all pair conflicts, fixed core, net old removed. Record any SAT subset, all infeasible if exhaustive. For flow support brute force feasible type→clique assignments, count support for edge if any assignment uses it; compare SCC. No need full continuous geometry for these logic cases. In actual PC use simple exact rational toy geometry and known conflict adjacency separate. Keep unit fixture test-time capped; actual benchmark real-scale. 
