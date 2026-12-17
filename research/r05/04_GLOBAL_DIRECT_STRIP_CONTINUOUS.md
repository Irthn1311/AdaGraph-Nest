# 04 — Global & continuous engines D2, D3, D6

## 1. D2 fixed-sheet feasibility
For each k input kq_i copies, one bin [0,L]×[0,W], continuous rotation, no mirror, native item-item gap g_s, item-bin margin δ_w. Request feasibility for exactly all copies; validate count/original geometry. Engine may use search heuristics/tree search; return without solution is not proven infeasible. If native offers exact certificate, verify assumptions and scope before changing global bound.

Public documentation checked 17-12-2026: PackingSolver irregular describes concave polygons, circles, continuous rotations, feasibility and item spacing/item-bin spacing: https://fontanf.github.io/packingsolver/irregular.html and https://github.com/fontanf/packingsolver. Documented capability ≠ tested executable capability; pin commit/tag, audit API/CLI actual method, license, offline availability, timeout and output metadata. Use objective feasibility, one rectangle bin, copies kq_i, allowed_rotation range [0,360] (mirroring off), item-item minimum spacing, item-bin minimum spacing=δ_w as documented; check exact field location/type per pinned mode. Circle native if parity; derive actual frame from translated/rotated fixture. If approximations/discrete resolution internally, mark heuristic. No assumed warm-start API; if unsupported run standalone.
Logical adapter mapping (not API schema):
    objective=feasibility; rectangle bin width=6000 height=1500 copies=1
    bin item_bin_minimum_spacing=δ_w; parameters item_item_minimum_spacing=g_s
    type circle(center local 0, radius 5), copies=3
    type polygon([(0,0),(40,0),(40,20),(0,20)]), copies=6, allowed rotation [0,360], mirror=false
Choose g_s by calibration, not a hardcoded setpoint. Confirm exact shape schema and mirror/default in chosen build.
```text
DIRECT(k,B,seed,snapshot?):
  if !eligible(capability,k,resources): return UNSUPPORTED
  instance=convert_exact_target(input,k,policy)
  call adapter within absolute deadline and worker cap
  stream/import layouts with declared capabilities
  for layout:
      transform back; if geometry valid partial: retain
      if target counts: certify serialized original geometry; emit
  return status (no-solution, timeout, unsupported, verified, error)
```
Native knapsack independent comparator or partial F not grouped objective unless grouped formulation. Use native feasibility at fixed k to avoid profit mismatch. No force own direct engine.

## 2. D3 strip conversion and wall correction
Strip packing: given kq_i items and fixed height, minimize length ℓ. Physical layout fitting sheet yields feasible target. Sparrow strip heuristic uses Jagua; exploration/compression and warm start, seed/time/workers documented in upstream README https://github.com/JeroenGar/sparrow. Jagua release notes https://github.com/JeroenGar/jagua-rs/releases state separation may apply to item and container; version semantics differ. Historical P1 spyrrow 0.10.0/Sparrow 0.3.0 used correction; provisional CLI adapter has different stated schema. Audit actual version; no universal correction constant.

Generalized boundary model: assume engine imposes effective item-to-wall margins μ_x-, μ_x+, μ_y-, μ_y+ on original/conservative representations. Want physical margin δ_w. Choose H'=W+μ_y-+μ_y+−2δ_w, allowable length L'=L+μ_x-+μ_x+−2δ_w, translation Δ=(δ_w−μ_x-,δ_w−μ_y-). Equal margin μ=g_s/2 yields H'=W+g_s−2δ_w, L'=L+g_s−2δ_w, Δ=δ_w−g_s/2. Follows from admissible [μ,H'−μ] mapping to [δ_w,W−δ_w]. Apply only if measured/well-defined μ; some engines shrink/inflate container, proxy semantics differ. P1 observed boundary artifact and used shift; don't extrapolate μ to new version. Verify original after transform. Prefer separate clearance/wall control if available.
Circle unsupported by chosen strip backend: circumscribed m-gon radius r/cos(π/m), optional margin. Contains true disk if exact conservative construction; round carefully. May lose space; inscribed approximation can yield invalid circle. Circle anchor correct despite backend orientation. Compare direct native analytic circle and outer-approx strip.
```text
STRIP(k,budget,seed,warm?):
  map k*q_i originals (or conservative search shapes)
  validate separation/wall semantics, configure H'
  run strip solver; get layout and length
  reconstruct original poses in physical frame
  if true extents fit: globally shift if helpful, verify counts and output
  else: retain oversize WORKING snapshot, crop+repair if eligible
```
Backend ℓ diagnostic not final objective. Check actual extents/gap. Global translation fits if x-span≤L−2δ_w and y-span≤W−2δ_w; pair distances invariant. Choose shift align min or preserve vacancy; exact verify; no scale. Oversized x layout: choose windows [a,a+L] containing entire shapes; shape x-range [l_j,r_j] contributes when a∈[r_j−L,l_j]. Discard invalid intervals (width>L), ensure whole y extents in fixed height or handle joint y translation. Sort endpoints and sweep counts per type, maintain n(a)=min floor(c_i(a)/q_i); O(N log N+events*m) simple. Ties endpoints closed, safe arithmetic; evaluate translated layout and verify. With δ_w, replace allowable span by L−2δ_w and anchor shift accordingly. Exact over selected fixed geometry in ideal 1D crop, not global. Optional 2D event combos O(N²) candidate windows naive with counts more expensive; heuristic samples allowed. Crop then trim/restore quota D4; compare time vs direct.

## 3. Native continuous optimization alternative
If backend unavailable/insufficient, or own engine variant: continuous SE(2) positions/angles for all target copies, infeasible working allowed.
    Ψ=λ_w Σ_wall severity² + Σ_pairs w_ab ℓ_ab(p_a,p_b).
ℓ nonnegative; for disjoint pairs use gap deficit max(0,g_s−d)². For overlap d=0 flat gradient; use signed penetration estimate, distance to C-obstacle boundary, overlap area or surrogate separator gradients. Approx loss not certificate; Ψ=0 verify exact.
- Init D0/D1 partial, insert missing copies in least-collision positions or random seeds/direct/strip.
- Select conflicting item, candidate moves/coordinate descent over x,y,θ; local samples, step shrink, C-space hints. Move evaluation updates incident bounds/pairs only; exact/proxy status tracked.
- Guided local search: persistent violation weights w_ab←min(w_max,w_ab+η*normalized_violation), decay/reset on regime change; tie noise/restarts. Compare unweighted. Weight update heuristic no global minimum guarantee.
- Coordinated shift LP with fixed angles: choose separating line normal n per relevant pair for convex pieces. Enforce n·t_b−n·t_a≥h_A(n)+h_B(−n)+g_s (rotated local supports h). Sufficient directional separation, not necessary for concave layouts. Hull may over-restrict. Convex decomposition pairs can use different normals, more constraints. Add wall linear bounds; objective compress span or improve slack. Recompute after moves verify. Not global if normals fixed.
- Alternate separation and compression (strip length/active region). For fixed sheet compact one side if creates space; can worsen topology. After valid target n, try k+1.
```text
CONTINUOUS(F,k,B):
  S ← full target copies (may violate) using warmstart + missing
  while budget:
     update sparse violations
     if none under exact policy: emit to verifier; return or perturb
     select violated item/neighborhood
     propose translations/rotations/restarts; evaluate local Ψ
     accept improved or exploration move; update revision
     if stagnation: reweight/change angle samples/enlarge/restart
  return best working states, not UNSAT
```
D6 hybrid discrete/continuous: finite exact pool compatible partial or full then continuous refinement generates new candidates; or continuous near-feasible target -> release conflict subset and finite solve. Scope certificate finite pool, no graph share stale after move.
## 4. Backend audit matrix
| Candidate | Documented or historical | R0.5 production requirements |
|---|---|---|
| PackingSolver irregular | feasibility, circles/polygons, continuous rotation, item/item & item/bin spacing docs | version/license, exact schema, gap, frame, stop, threads, counts, official parity, offline |
| Sparrow/Jagua | strip exploration/compression, warm-start CLI, separation docs; historical spyrrow pilot | pin actual semantics/margins, circle proxy, frame, stop, license, memory/time, fair comparator |
| Existing P0/P1 | prototype, 12 reused inputs | audit old bugs, not assume official checker, reproduce selective signals |
| In-house continuous | design only | geometry/penalty, stop, probe against stronger eligible backend |
| Finite pool MILP/CP solver | mathematical model in 05 | chosen solver license, vars, stop/status, verify, real speed |
No claim license compatible until inspect chosen commits and contest rules; full external solver use consult BTC. Reuse as core if stronger, do not present upstream implementation as ours.
