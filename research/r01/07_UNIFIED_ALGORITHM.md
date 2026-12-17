# 07 — Unified algorithm design (thiết kế đề xuất, chưa chạy)

## Ý tưởng tổng thể
Không phải nhiều model độc lập trả lời rồi ghép. Một solver chia sẻ immutable problem, best valid layout, pool working states. Geometry bảo đảm đúng; optimization sinh phương án; graph mô tả quan hệ tương tác; controller chọn hành động theo trạng thái; validator có quyền phủ quyết. Mọi module phải có đường tắt về baseline.

```mermaid
flowchart TD
    I[Input và luật] --> P[Chuẩn hóa và type cache]
    P --> F[Fast feasible constructor]
    F --> V[Independent validator]
    V --> B[Best valid incumbent]
    B --> T[Target n+1 hoặc target nhảy]
    T --> C[Budget-aware controller]
    P --> M[Soft motif catalog]
    M --> C
    C --> G[Global separation và restart]
    C --> H[Pattern-assisted construction]
    C --> J[Harvest direct single joint repair]
    C --> K[Compaction và local refinement]
    G --> W[Working proposal pool]
    H --> W
    J --> W
    K --> W
    W --> V
    W --> C
    B --> O[Checkpoint và export]
```

## 1. Target manager
Input types S_i, q_i, rectangle, δ. Compute UB. Get valid incumbent L. Begin with k=L.n+1; opportunistic jump toward UB if prior global progress strong or many gaps between area bound and current n. If k large yields near-miss, keep proposal for k and optionally downshift. When valid k found, promote, reset stale deficit graph, update target. Failed attempt stores reason (timeout/candidate exhaustion/overlap) not infeasibility. If LB=UB and UB reliable, stop; avoid pointless search if runtime tie matters. Use objective only at valid commit.

## 2. Geometric motif catalog (mẫu ghép)
For type pair a,b (may same type), consider relative orientation samples informed by long edges, convex hull support directions, stochastic; anchor a. Generate contact translations from NFP or contact sampling. Check actual clearance. Score candidates using e.g. union AABB fill, convex hull waste, boundary interlock potential, combined count vector, diversity of orientations. Maintain top K diverse templates by normalized score, include independent singles. Relative pose template stores original type ids, rotations and translations; no flip. Deduplicate symmetry under allowed rotations. Motif creation/search incurs budget; if cache low hit or time exhausted, skip. Use fair comparison to contact-only builder so H2 tests reuse, not better geometry baseline.

Multi-type motifs expand promising pairs up to small cap (2–4 pieces provisional), greedily add complementary shape while maintaining validity. Count vector u_m <= remaining demand. Can choose motifs with heuristic weighted marginal coverage; do not assume highest density motif is globally optimal. Place motif as group candidate and test all constituent shapes, not just motif bounding box. Keep constraints soft: each constituent may move independently in global/repair; protect motif only as a temporary hint. Boundary salvage: break template, insert residuals, cross-boundary interlock. Never require a whole set physically grouped.

## 3. Global backbone
Try stock-style strip solver adapted to repeated n or k, preserve actual original geometry and target demands. Alternative fixed sheet solver: initialize from incumbent + missing copies, allow temporary overlap and boundary violations only in working state, optimize penalty sum collision and outside terms toward zero. Use pair weights/decay or restart, preserving valid incumbent. Local position updates combine contact-based proposals, random/global relocation, continuous coordinate refinement. Penalty zero is candidate for validation, not proof. Global arm can ingest seed motif or repaired near-miss. If only external CLI available, use wrapper with process deadline and typed adapters; do not assume it accepts arbitrary partial state.

## 4. Repair subsystem
Harvest input either a valid strip slightly too long (shift windows preserving full original shapes), or repairable partially feasible proposal after independent extraction of feasible subset. Actual count c_i in valid subset, d_i=max(0,k*q_i−c_i). Remove overrepresented copies when needed only in working state. Choose direct insertion by scarcity/difficulty, local rotation/translation candidate. If stall, single ejection: remove small blocker set B(p), insert deficit, reinsert all blockers (including same type), rollback if worse unless allowed in working state. Joint repair selects bounded multiple missing copies:
- vertices D: actual missing copy IDs (or type tokens expanded lazily).
- vertices P: proposed pose with copy/type, transform, clearance, pocket id, cost.
- vertices B: placed copy IDs that block P. Edges D→P and P→B. P↔P conflicts if same deficit copy, overlapping/clearance violation, over-count. Maintain local candidate conflicts lazily; density dependent.
- Select groups of candidate poses P* with no mutual conflict, each missing copy ≤1, bounded blocker union B*=∪B(p). Ranking provisional: priority toward rarer/harder deficit, coverage, minimize |B*|/area/expected reinsertion cost; not sum |B(p)| since shared blockers matter.
- Remove union, place selected candidates, reinsert all removed copies, recompute d; evaluate valid subset. Use beam/greedy limited expansion, optional exact finite conflict problem when small. Enforce cap on candidate count, blocker budget, time; full enumeration is exponential. No claim complete search.
- If temporary state improves deficit but has lost feasible n, keep it only in proposal store; never overwrite incumbent. After stall, switch to global compaction/restart.

Finite-pose local choice formulation: binary x_p selected, z_b ejected. For each deficit copy sum x_p≤1; each conflict pair x_p+x_q≤1; x_p≤z_b for each blocker; sum z_b≤Bmax. Maximize weighted coverage minus ejection proxy. A solution to this model still requires reinsertion and final validation; objective/resources not equal full continuum. A blocker may be another candidate's current placement; enforce copy identity and avoid duplication.

## 5. Compaction
For valid n: shrink occupied span by targeted sliding/rotation to make useful residual pocket, not merely area of bounding box. Evaluate resulting ability to insert k. For tentative k: global separation, repair around pocket bottleneck, clear longest blocking chain. Compare before/after near-miss features. If n unchanged, time-scoring matters—stop if no credible gain and allowed tie. Avoid cosmetic packing as goal.

## 6. Decision policy
State feature vector = (LB, target, UB−LB, elapsed/remaining, |d|, missing area/A_set, distinct missing types, excess strip length/L, overlap/boundary penalty, pocket descriptors, candidate count, blocker estimates, history improvement rate, operator cost).
Available arms = feasible constructor (if none), global continue/restart, soft motif seed, harvest, direct, single, joint, compaction. Feature missing represented explicitly; never treat missing as zero. Rule v0: secure incumbent first; consider cheap direct/single when validated subset has low deficit and candidates; joint only when multiple deficits interact and single stalls; use global if heavy overlap/no candidate or repeated repair stalls; motif if type repetition and cache coverage plausible. Exact thresholds intentionally open until dev. Use a tiny initial budget for motif/repair so global not starved, preserve exploration probability.

ALNS v1: moving utility estimate per operator, normalized by cost, mixture exploration, decay older observations; contextual bandit optional (e.g. regularized linear model on normalized state and operator). Primary reward r = Δvalid_n (or normalized ΔWA across instances, subject to official aggregation); side reward only within same target for genuine deficit or collision improvement, bounded so one validated set dominates; cost measured including feature/graph. Credit delayed improvements cautiously; individual action reward noisy, track episode/sequence. Reset per instance unless offline policy allowed. No deep training now. Do not force all actions to be tried at end deadline.

## 7. Pseudocode (conceptual)
```text
deadline = start + budget
problem = parse_and_validate()
best = try_fast_complete_layout(problem, time_slice)
commit_if_independently_valid(best)
while enough_time_for_safe_checkpoint():
    target = target_manager(best, upper_bound, state_pool)
    available = list_arms(target, capabilities, time_remaining)
    if available empty or target impossible by proven bound: break
    state = choose_proposal(best, target, state_pool)
    action = router(features(state), available)
    result = bounded_operator(action, state, deadline - export_reserve)
    if result.complete:
        test_original_geometry_and_counts(result)
        atomic_commit_if_better(result)
    retain_bounded_working_proposals(result)
    update_trace_and_router_feedback(actual_cost, confirmed_gain, diagnostics)
return last_verified_committed_output
```

## 8. Where research ends and engineering begins
Not imperative to implement all modules. First compare global-only, motif-only seed plus same global, direct/single, joint, fixed schedule, adaptive by controlled switches. Design C is an integration hypothesis. If data contradict motifs/graph/router, remove. Baseline no external API unless explicitly permitted.
