# 02 — Mathematics, Geometry & Independent Validator (normative specification)

## 1. Canonical mathematical problem
R=[0,L]×[0,W], L=6000, W=1500 (mm); g=1; each type i has connected compact solid S_i, area a_i>0, quota q_i>0. q_total≤40, m≤30, polygon 3–256 vertices. circle radius integer ≥1, polygons simple CCW, no holes, no consecutive coincident vertices, collinear allowed, original coordinates ≤6 decimal digits. Local anchor polygon first raw vertex a, circle origin; pose t+Rot(theta)(S_i−a), theta∈[0,2pi), no reflection/scale. Use radians in canonical, positive CCW, y upward. Output polygon vertices ordered exactly as input after isometry; circle original radius & center. Physical UID internal, type id string (not integer); type and set distinct.

For fixed k: find exactly k q_i placements per type contained in R and every pair solid distance≥g. F(k) feasible⇒F(j) for 0≤j≤k by removing whole kits. Heuristic failed call at k NOT evidence F(k) impossible. No binary search on heuristic failure. If a sound global infeasible at k with original judge policy, k and above can be excluded.
A_kit=sum q_i a_i. WA_t=L_t W_t−n_t A_kit,t; maximize n within one test. Aggregate WA=sum WA_t, NOT total n. <0.01 mm² difference is declared tie in supplied problem text, not transitive across three scores: 0,.006,.012. Store unrounded individual/aggregate, compare pairwise after BTC clarification; do not sort with fuzzy comparator. Judge runtime whole invocation, timing details pending. Article 15/16 jury scores independent from WA leaderboard. Supplied text says invalid sets deducted in one section, invalid test WA=LW in final; treat any invalid as zero conservative dev, preserve official checker response when available, never rely on partial invalid acceptance.

K(F)=min_i floor(count_i(F)/q_i) only for verified/geometry-valid F (under same region). For valid sheet F, subset trim deterministic Kq_i of each type; deletion cannot create collision; group set_id=1..K using index per type // q_i. No spatial adjacency within kit required. For working overlapping states use deficit d_i=max(0,kq_i−c_i) and violations separately, not K as feasible n. If counts above target, define surplus for archive/trim; keep optional old positions in D5 instead of assuming surplus locked.

## 2. Certified upper bounds
Judge-model R_eps=[−eps,L+eps]×[−eps,W+eps], g_j=g−eps, eps=1e−6. Mathematical model of fitted solid exact isometry; actual checker uses double, parity remains pending. Ideal area bound floor(LW/A_kit); judge tolerance bound floor((L+2eps)(W+2eps)/A_kit). Never use tighter strict-search bound to claim official global impossibility.
For strictly 0<r<g_j/2, expanded solids S_i⊕closed_disk(r) disjoint because distance≥g_j>2r. They all lie in expanded rectangle. If p_i=perimeter(conv S_i) of each single connected shape, then
    area(S_i⊕D_r) ≥ a_i + r*p_i + pi*r².
Reason: outward distance sublevel sets are connected; almost every t>0 outer boundary perimeter ≥ perimeter(conv(S_i⊕D_t)); conv commutes with Minkowski sum of disk; convex Steiner perimeter p_i+2pi*t. Coarea for distance function integrates perimeter of parallel sets (a.e. |grad dist|=1 outside). The area gain ≥∫_0^r(p_i+2pi*t)dt. Convex and circle equal. Concave does not allow replacing a_i by hull area; hull perim lower bound stronger/equal Brunn–Minkowski perim term (isoperimetric hull). Does not extend to disconnected union as written.
U_gap = floor( [L'W'+2r(L'+W')+pi*r²] / [sum_i q_i(a_i+r*p_i+pi*r²)] ), L'=L+2eps,W'=W+2eps.
Combine min of sound bounds (area, gap, type fit). Shoelace decimal exact/rational; pi, hull length outward interval and arithmetic with proven upper numerator/lower positive denominator; strict r safe. If cannot certify finite arithmetic use unknown/fallback. If U<best.n, disable bound & log conflict, investigation not silently clamp. U=best.n allows stop only under correct judge policy, all assumptions and proof token. R06 numeric descriptive exercise 282→278 over 12, none reached by historical best. Not proof of speed. Type fit: must prove set of angles satisfying both width AND height empty (interval cover with conservative bounds), not two independent minima. Circle diam too large immediate. Exact global proof rare; default ranking estimated U only.
 
## 3. Geometry relations & predicate tiers
At fixed theta, shape A=Rot(theta)(S_i−anchor), anchor wall domain [delta_w−min_x A,L−delta_w−max_x A] × [delta_w−min_y A,W−delta_w−max_y A]. Strict search uses g_s≥1, delta_w≥0 (config profiles strict equality branch g_s=1,delta_w=0 required; optional slack). Verifier attempts official g_j/R_eps. Do not deliberately exploit epsilon.
**Forbidden region** for Q fixed and translation t:
    C_forbid = { t : dist(Q,A+t) < g_s } = Q ⊕ (−A) ⊕ open_disk(g_s).
Proof: t=q−a+u with |u|<g_s (compact shapes attain pair min). Equality allowed, including zero-width/isolated feasible loci. Interior of closed disk offset not equal generally: U-groove gap exactly q permits centerline but interior closed offset includes it. Approx NFP boundary just suggestion unless proof of enclosure direction. Treat line/point contact candidates; do not rely polygon clipping library regularizing them. NFP cache key shape digests/relative exact orientation/policy/backend.
 
Search geometry returns relation = COMPATIBLE | CONFLICT | UNKNOWN, gap interval, witness, policy_scope:
- outward AABB separation lower bound, outer shape distance lower; safe if lower≥g_s. Overlap of outer boxes/proxies not collision.
- inner shapes distance upper; if upper<g_s conflict. Raster/EDT/simplification scoring only unless enclosure proof. Exact source circle analytic, convex hull proxy, convex decomposition unions valid only certified exact coverage. 
- reference narrowphase: closed solid test edges incl touch/collinear/orientation; containing other polygon or disk counts intersect→0. Otherwise min segment-segment distances (endpoint projection), circle-circle center distance−r1−r2 clipped 0, circle-poly center inside→0 else min center−edge distance−r clipped. For well-formed simple closed shapes. Use squared comparisons where safe, avoid unjustified rounding. For near thresholds recompute intervals/higher precision then UNKNOWN, not false pass. Wall bounds from fitted original extents + circle radius.
- pose cell center displacement H=sqrt(hx²+hy²)+2rho sin(h/2), rho upper radius from correct anchor, h shortest angular difference ∈[0,pi]. Outward round H. Fixed shape distance bounded by [d_lower−H,d_upper+H]; all compatible if lower−H≥g_s, all conflict if upper+H<g_s; else UNKNOWN/split. Two variable cells sum H. For wall, extrema shift ≤H; compare interval extremes including a witness point for definite violation. No coverage proof means no global UNSAT. 
- candidate generator uses exact angle samples, contact/side/bbox/edge alignment/EDT/low-discrepancy/perturb/motif/cell; test each candidate; when repair allows blockers, requery all relevant fixed shapes and carry unresolved separately. Empty sampled P = not global impossible.
 
## 4. Independent verifier — reference algorithm
Input spec explicitly differentiates malformed JSON vs legal problem. Strict parse reject duplicate keys, non-finite NaN/Infinity, booleans as numbers, wrong lengths/dimensions, invalid identifier/type/quantity, missing fields, both polygon & circle, shape invalidity per accepted input policy. Input has official promises (no need expensive parser validation every invocation unless necessary); verifier must fail closed if assumption uncertain. Unknown extra fields: own output schema disallows, official behavior pending. set_id integer; own writer positive contiguous, do NOT claim official rejects nonpositive/noncontiguous without actual checker. IDs strings, count exact per set. Repeated geometric position distinct pieces would violate gap; duplicates serialized object/UID rejected by parser/geometry/quota.
Polygon fitted from serialized Q in original order to P (means pbar,qbar; centered p',q'; u=sum dot; v=sum cross; theta=atan2(v,u); b=qbar−R pbar). Use stable summation/higher precision, handle u=v=0 ties/near-degenerate (unknown if insufficient precision; official tie implementation pending). Check max residual≤eps using fits, no geometry on raw rounded vertices; checker uses fitted shape for all wall/gap. Rotation-only generation prevents intentional reflection; near-symmetry/tiny geometry may have mirror-like submitted coordinates residual≤eps, so fit residual alone not absolute reflection classifier in tolerance. Circles use analytic original radius and center. Serialize explicit decimal/float precision sufficient (recommendation ≥9 digits after decimal, verify exact bytes after); avoid unstable trigonometric equality. Search geometry may differ; independent validator must not certify using search proxy.
```text
verify_bytes(problem, raw, policy):
  reject over resource bounds / malformed JSON; decode raw (no normalization)
  fits=[], counts_by_set={}
  for placement in list:
     resolve type, validate exact fields and sizes
     fit original rigid shape or analytic disk
     if invalid/UNKNOWN under checker model: return INVALID/UNKNOWN diagnostics
     check wall model R_eps; count grouped quotas
     fits.append(canonical fitted solid)
  for each unordered pair (safe broadphase, independent narrowphase):
     if distance < g_j with proof: INVALID
     if unknown: UNKNOWN
  verify each set contains exact quotas, counts and n 
  WA derive from original A_kit; bind proof token to exact problem/raw/model/verifier digest 
  return VALIDATED_BYTES(raw_digest, n, WA_interval, model_scope, verifier_version)
```
VALIDATED means local independent checker model, not official judge verification. Empty placements accepted on valid input; confirm raw & token on startup; never assume arbitrary malformed input receives valid result. On worker invalid/unknown retain prior bytes. Only parent commit after token hash and n. Near-fits under search exact boundary allowed if local judge criteria certified; uncertain fail closed (may lose some valid layouts; track cause); prefer separate slack variant for robustness. Never edit bytes after verify, no output auto-rounding or adding metadata. 
Fixtures T01–T30 in fixtures/. Verifier parity on real official checker, generated near-boundary and exact-fit (positive/negative control), compare original model and official output; log disagreement and remediate before release, not hide by tightening until all borderline cases discarded.
