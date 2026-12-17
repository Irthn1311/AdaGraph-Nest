# 02 — Hình học, kernel và miền ứng viên

## 1. Canonical frame
Với polygon raw ordered v_j, anchor a=v_0 (provisional; engine may use other origin). Local u_j=v_j−a, canonical t=location of anchor, pose Qi=t+Rotθ*u_j. Circle center t; θ irrelevant. Nếu engine dùng raw coordinates v and transform Rv+b, canonical t=Ra+b. Nếu engine centered local around a_e: R(v−a_e)+b_e => t=b_e+R(a−a_e). Never assume raw translate or axis orientation. Convert radians/degrees and direction explicit. Input source immutable even if engine simplification or outer polygon representation. Reconstruct original ordered vertices for output. Use at least 9 decimal places as recommended; actual serialization check required; no reserialize after verification.

## 2. Independent checker design
Best-fit rigid least-squares in 2D: mean raw p̄, mean submitted q̄. Center p'_j,q'_j. Let u=Σ dot(p'_j,q'_j), v=Σ cross(p'_j,q'_j). θ=atan2(v,u) (equiv complex optimal rotation), b=q̄−Rθ p̄. For all j require ||q_j−(Rθ p_j+b)||≤ε; fit geometry using Rθ p_j+b as official spec, not rounded q_j. Reflection excluded by rotation-only and residual. Handle degenerate u,v, overflow, very small shape; stable summation, recompute precision, fail closed when unclear until checker parity verified. No arbitrary input tolerance that permits mirroring/scaling. Degenerate best-fit branch tie must match official implementation once available.
Circle: validate center finite and use original exact radius. Check wall via min/max x/y of fitted polygon or center±r; compare with Rε. Pair broad-phase conservative; narrowphase:
- circle-circle: max(0, norm(c1−c2)−r1−r2), squared comparison where safe.
- circle-poly: if c inside/on polygon distance 0; else min point-to-segment distance d, return max(0,d−r). If disk contains polygon, d≤r as expected.
- poly-poly: test edge intersection incl collinear/touch; test containment (one point from each polygon), else min over segment pair distances. For disjoint segments in 2D, minimum endpoint-to-other-segment distances suffices. For point x and [a,b], project λ=clamp(dot(x−a,b−a)/||b−a||²,0,1), distance squared ||x−(a+λ(b−a))||². Degenerate segment guarded. Use robust orientation and interval/exact predicate near contact. Concave solid containment point-in-polygon with boundary handled. For m_i,m_j vertices naive O(m_i m_j); segment BVH can reduce average not guarantee.
If any pair/wall/residual unknown, fail closed. Check all placements/sets, no duplicates, piece id valid and counts exactly q_i in each set; set IDs int. Output digest ties bytes/input/policy/version. Independent verifier SHOULD NOT reuse optimizer geometry's approximation; use separate narrow-phase reference even if some mathematical primitive shared. Checker official floating semantics may differ near epsilon; safe search δ padding reserve and parity harness. Independent geometry reference vs official checker not synonymous.

## 3. Hierarchical search kernel and proof direction
Store immutable shape: original vertices, triangulation/convex decomposition optional, outward bbox, radius bound ρ=max||u_j||, area estimate and certified intervals. Precompute angle transforms only for sampled exact keyed angles; bucket nearest angle for ranking, not hard compatibility.
- AABB distance lower bound for solid distance. If lower bound ≥g_search, can skip pair (round outward); otherwise unknown, not automatically collision.
- Outer proxies O⊇A, O'⊇B: distance(O,O')≤distance(A,B), so sufficiently distant outer => valid pair. Outer overlap alone not fatal. Inner proxies I⊆A,J⊆B: distance(I,J)≥distance(A,B), so inner distance<g_search certifies conflict. Convex hull as outer; inscribed disks and conservative inner decomposition. Use δ safety and certificate direction.
- Raster/EDT/scanline heuristic for occupancy, pockets, scores; sampled distance not exact geometric bound unless conservative grid enclosure proven. GJK only convex sets (possibly decomposition pairs); concave hull cannot replace exact shape for validity. Jagua-inspired filter tree and surrogates optional, not assume currently compatible with contest.
- Kernel returns COMPATIBLE / CONFLICT / UNKNOWN with scope and numeric policy. Search may use stricter g_search=g+δ (δ>=0 calibrated) and wall_margin δ_w; actual judge tolerances separate. Unknown not stored as true conflict for flow.
Cost: for N placed, naive query O(N * m_i*m_j). Spatial index (dynamic AABB tree or grid) output-sensitive expected; worst N. Batch SIMD transforms/evaluations optional on PC. Cache key type pair, angle exact key, gap policy/proxy error/geometry version; pair dynamic relation additionally relative t or snapshot revision. Do not use rounded cache as hard proof.

## 4. Fixed-angle configuration space (C-space)
For rotated A_i(θ)=Rθ(S_i−a_i), its feasible anchor domain against sheet at wall margin δ_w is rectangle
    x∈[δ_w−min_x A_i, L−δ_w−max_x A_i];
    y∈[δ_w−min_y A_i, W−δ_w−max_y A_i].
At exact target gap g_s>0, obstacle from fixed shape Q is
    C(Q,i,θ) = Q ⊕ (−A_i(θ)) ⊕ D_{g_s}.
Translations in interior of forbidden region have distance<g_s (boundary convention verify exactly; numerical approximation may include/exclude contact). Compute Minkowski sums via valid decomposition+union for concavity/holes in resulting C-space or analytic disk operations; NFP/offset polygon approximate arcs with explicit direction. No need whole NFP for every placed pose; type pair relative angle allows transform in fixed frame; clip to anchor domain. Exact kernel validates generated boundary contact.
NFP cache expensive for many relative angles; lazy build with caps. Baseline simple edge/vertex contacts, corners, scanline/raster hints; geometry validity independent generation.

## 5. Candidate generator SPEC (stream per type)
Input F, i, allowed orientation domain continuous, target k, budget, purpose (direct / repair), optional region Rloc and blocker allowance. Output candidate records tagged exact policy/revision, blocker list, source, clearance/score, no guarantee complete.
```text
GENERATE(F,i,spec,budget):
  Θ ← {0,π/2,π,3π/2} + pairwise edge alignment hints + motif rotations
  if circle: Θ={0}
  rank and deduplicate angles; admit random / low-discrepancy samples
  for θ in angle agenda (adaptive, respect budget):
    H ← anchor_domain(i,θ)
    if H empty: continue
    sources ← corners/side points(H)
      + contacts (fixed shape boundary offset, vertex-edge/edge-edge hints)
      + intersections of candidate C-space boundaries with each other and H
      + free-space EDT peaks, coarse scanline, anchor samples
      + imported/motif relative poses and local perturbations
    for t in prioritized bounded stream:
      if not exact-in-wall: continue
      B ← exact blocker query against F (UNKNOWN handled separately)
      if direct and B nonempty: keep for repair only
      if blocker allowance permits: emit with B, policy, revision
    refine high-promise translation/angle cells and contact neighborhoods
```
Angle alignment uses α_fixed−α_movable and +π (parallel/opposed), both modulo 2π. Ranking only, not complete. Edge gaps require offsets normal (at contact, g_s), intersections of two contact constraints for tight placements. Concave nesting especially important; bbox contact alone misses holes/indentations. Random/space-filling fallback improves coverage. Dedup by exact canonical pose key or approximate cluster only for heuristic sampling; never claim rejected poses equivalent unless proved. Rloc restricts sampled domain not global infeasibility. Complexity: candidate count M; broadphase + narrowphase per candidate, NFP generation potentially superlinear output size; budget any contact-pair intersection enumeration.

## 6. Continuous cells and certified pruning
Cell t∈box center t0 half widths hx,hy; θ in interval halfwidth hθ≤π (split wrapped intervals). For any p in cell,
    H=√(hx²+hy²)+2ρ sin(hθ/2)
bounds Hausdorff displacement from sample polygon at center pose. For fixed Q, |dist(A(p),Q)−d0|≤H. d0 lower≥g_s+H -> all poses meet gap. d0 upper+H<g_s -> all poses violate pair gap; proof conservative. For two variable cells use H1+H2. Wall extrema move ≤H, so center bbox outward via H; if all points of bounding range within wall, pass; if some extremum definitely outside by >H, conflict whole cell. Else split translation or angle largest displacement contribution. If d0 uncertain, no hard prune. Finite branch-and-bound over all SE(2) cells could give bound only with coverage proof, robust arithmetic, full termination. In current system cells expand pool and accelerate search; unresolved cells/timeout mean unknown. 
Example: ρ=100mm, hθ=1° (π/180 rad), hx=hy=0 -> H≈1.745mm, larger than gap. Coarse angle samples cannot certify arbitrary rotation; adaptive refine near contact.
