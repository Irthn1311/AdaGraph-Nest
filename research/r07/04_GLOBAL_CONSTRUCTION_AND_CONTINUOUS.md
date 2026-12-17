# 04 — Engine algorithms D0/D1/D2/D3/D6 (design; no benchmark)
## 1. D0: quota contact builder (bộ dựng tiếp xúc)
Given clean F and target k, d_i. Rank type by relative deficit, shape difficulty, scarcity of candidate regions. Generate orientations base cardinal, edge-edge alignment, relative motifs, low-discrepancy/random; circle theta=0. Anchors sheet corners/sides, offset contacts/intersections, concave pocket/scanline/EDT proxies/local perturb. Exact scoped relation vs F; unknown not admissible. Score blend span growth/L, y/W, negative contact gain, fragmentation and opportunity loss (sample scarce type poses blocked, weight d_i). Normalize, cap expensive features, measure cost.
```text
F=source or empty; while eligible:
  establish k, compute deficits; if complete clean emit candidate; try higher k
  rank deficient types; for each i until accepted:
    stream candidates from bounded angle/region agenda
    filter wall and pair gap; select BL/best fit/RCL/slot preservation
    if candidate exists: transactional add; update counts/index; emit periodically; break
  if stalled: refine angles/regions, branch/order/restart/beam; else return partial
```
Rule choice (BL, contact, pocket etc.) separate from order/angle; genetic real-valued keys or GRASP multistart optional. D0 full-budget vector baseline unlike P0 box greedy. Beam retains diverse partials, bounded bytes. Not exact continuous search.
## 2. D1: pattern/motif & lattice constructor (khai thác mẫu)
Pattern (member original types/local poses, m_i inventory, anchor, exact internal-valid under gap policy, envelope, provenance). Singles then relative pair orientation (global rotation free), contact complementary concavity, multi-member expansion, Pareto density vs span vs inventory. Density heuristic. Whole motif transform each member; check against F and each other, wall. Envelope overlap not definitive; envelope separation sufficient if conservative. Membership soft/breakable; no adjacency requirement.
Inventory plan y_p integer≥0, sum m_ip*y_p≤d_i (surplus mode explicit); greedy/finite integer variant, fallback singles. Repeated motif lattice u,v: with radius R upper around anchor and U=[u,v], conflicting cross-shift ||U z||≤2R+g_s, so ||z||≤(2R+g_s)/lower_sigma_min(U) (positive certified). Enumerate all integer z in conservative disk/bbox, check member pairs for nonzero shifts; near-degenerate/too costly -> finite copies verify only. 1D uses ||u||. Rows alternating orientation via larger motif. 
D1 rank by supply=min floor(d_i/m_ip) and complementary density/remaining scarcity. Exact memberwise commit, split when fails, singles fallback. Motif bank lazy, cost charged. Transfer to D2/D3/D6, D4 generation, not single graph node unless explicit multi-member variables/linking/quota. Compare D1 vs D0 including discovery, downstream quality and rule selection vs order. No mandatory delay until strip fails.

## 3. D2: direct fixed-sheet search (đích k)
One bin, exactly kq_i copies, continuous rotation no mirror, gap g_s, wall delta_w. Native feasibility might heuristic; no UNSAT unless actual certified proof valid. PackingSolver irregular a candidate from R05 docs, not pin/probe now; do NOT assume literal [0,360] valid allowed_rotations syntax, confirm range/list/field on actual version. Separate parameter item-item gap and item-bin margin; probe actual combined circles/polygons/free angles, frame, license/contest.
```text
DIRECT(k,source,context):
  require model/capability/budget; convert originals/counts to pinned schema
  choose cold or supported warm/full/partial; validate seed in backend required semantics
  run within absolute subdeadline and aggregate cpu/memory cap
  parse output canonical original poses; region validity separately
  emit self-contained snapshots/scoped proof if independently checkable
  return statuses not parent VERIFIED
```
Bounded knapsack comparator: copies≤kq_i, positive profits, reaching all-copy total profit iff all copies chosen (exact arithmetic); below full profit not group objective, many A and no B can have high profit zero complete kits. Partial archive. Compare D2 independent vs D0/D1 seed, same-target continue if real, direct next k or jumps, D3/D6. 

## 4. D3: strip convert, crop, append, compress
Given kq_i, minimize length at fixed height. Valid strip true span fits allowed width and height -> can translate. A returned length>L merely upper bound on optimum; equivalent F(k) iff optimal strip length≤L under same policy. 
Version-specific wall margins original effective shapes μ_x−,μ_x+,μ_y−,μ_y+. If true admissible engine domain [μ−,D'−μ+] then
    L'=L+μ_x−+μ_x+−2delta_w; H'=W+μ_y−+μ_y+−2delta_w
    offset=(delta_w−μ_x−,delta_w−μ_y−)
If margin depends on shape/normals, constant not justified; measure both sides on original. Historical spyrrow 0.10.0/Sparrow 0.3.0 not extrapolated. E.g. μ=s=1.04, delta=.02 -> H'=1502.04, shift -1.02, illustrative not default. Test exact gap=1,delta=0 and separate slack. Circle proxy outer regular polygon radius r/cos(pi/m) only if circumscribed robust; verify original center/radius. 
Frame map for engine origin a_e, translation b_e: canonical t=b_e+Rot(theta)*(a_orig−a_e). If y-down conjugate frame/orientation sign, no physical mirror; degree/radian explicit. Probe asymmetric non-centered shape, circle anchors, both walls. True spans from original, not backend report.

1D crop when shared y shift exists: width L_w=L−2delta_w. Whole shape x=[l_j,r_j] fits for window start a∈[r_j−L_w,l_j]; ignore empty. Sweep sorted endpoints closed (add starts, evaluate, remove ends), update counts and K. Top windows K, deficit target, diverse topology/re-anchor. If full enumeration & robust arithmetic, exact max K among fixed 1D layout windows, not global. Translate delta_w−a and chosen y; preserve gap if clean, verify. If y span too large, 2D crop/solve; no proof from single-axis crop. Cost O(N log N+Nm) simple, separately verify/reconstruct top windows. 2D windows O(N²) combinations naive; heuristic budget. 
Cross-target warm full:
- Start b valid strip in destination policy. Build exactly (b+1)q_i by appending valid one-kit bundle to right of previous true bounds, horizontal gap≥g_s, same H' effective height and wall margins. Extend strip length appropriately. If no bundle found, cold/direct alternate, not impossibility. Optional >1 jump separate.
- Convert/reverify exact full initial under backend mode. If supported run compression for b+1. Full initial not partial, lock or checkpoint; don't pass b as b+1. Charge b and motif prep in end-to-end, distinguish conditioned probe.
- Compare cold b+1, same-target continuation, augmentation, direct target schedules. R06 34 raw failed rigid transform by diagonal witnesses; this rejects only whole saved layouts, not target, not new orientations or re-solve. Matching witness count lower bound for retained rigid block only.
```text
STRIP(k,src,ctx):
  convert policy/originals; choose full valid init if supported or cold
  run; reconstruct true original poses, check declared region
  if common transform fits sheet: emit clean candidate
  else emit oversize/near with reason
  if crop eligible: sweep windows -> clean proposals -> optional repair
```
No assumption actual checkpoint/resume, intermediate output. D3 standalone, crop off/on, D0 seed off/on. 
## 5. D6: continuous full-sheet & hybrid (standalone)
All kq_i poses may start overlapped (tag NEAR_FEASIBLE). Cold random/contact/pattern or warm missing copies. Proxy J=sum wall_severity² + weighted pair penalties; use penetration estimate / C-obstacle boundary distance / overlap area plus gap deficit (distance only flat at overlap). Bounds/penalties rank not certify. Sparse incident violations, select violated piece/neighborhood, x,y,theta moves, adaptive samples/contact, step shrink, weighted persistent violation updates capped, decay/restart; unweighted comparator. Recheck new pairs after move.
Coordinated shift LP fixed angles: choose unit n for each convex pair, support h_i around anchor. Sufficient n·(t_j−t_i)≥h_i(n)+h_j(−n)+g_s. Nonconvex exact convex decomposition pairs may choose independent normals but same physical-piece translation. Wall linear fixed angle, optimize slack/extent compaction; infeasible chosen normals not global UNSAT. Hull over-restricts. Rotate -> recompute support/constraints.
```text
initialize full target copies (cold/warm); S=layout
while budget:
  refresh violations
  if exact valid: emit; advance target or diversify/stop
  choose violated subset, coordinate/discrete/contact/LP proposal
  accept by proxy/exploration, update weights/cache/revision
  if stagnation: change neighborhoods/angles/restart
return working layouts, not UNSAT
```
D6 independent full target or hybrid; near-feasible→release clean core→D4/D5; do not count overlapping F by only trimming quotas. Every move rekeys finite proof. Compare D6 full budget with D2/D3, matched local D6 vs repair; charge optimizer cost.
