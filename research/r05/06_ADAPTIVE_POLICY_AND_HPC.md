# 06 — Bộ điều phối thích nghi (E) và HPC (F)

## 1. Decision problem (state-dependent routing)
Observation o at action boundary, before outcome:
- current verified b, target k, estimated/certified U (tags), valid partial counts c, deficits d, D; origin of working state and age, exact validity status;
- shape type count, quantity, normalized areas, convexity/elongation, circle/polygon mix; angle/contact diversity;
- P size by type, blocker counts/distribution, clique/flow deficit ratio if computed (missing feature explicitly absent, no extra work for every action);
- progress trace (verified gains, time since last gain, engine status, recent chosen actions), resource remaining wall, CPU tokens, memory limit, verification reserve;
- topology proxies from cheap occupancy/space estimates. No test filename/digest (digest only integrity), no future b, no external calls.
Action a=(engine D0..D6, snapshot, target, operator subtype, pool spec, allowed duration τ, CPU/memory allocation, seed); stop/checkpoint/expand/restart actions. Eligibility M(o):
capabilities tested, geometry policy aligned, wall budget > finish reserve+min action overhead, worker resources, certified target bound, snapshot current or imported immutable, no prohibited source. Policy can only choose mask; safety supervisor authoritative. Continuous actions discretized into budget classes for initial ranker; tune after measured overhead. E0 no adapt exact same engine set; E1 rule; E2 contextual/stat bandit; E3 learned survival/ranking; E4 within invocation update optional. No need LLM runtime.
## 2. First deterministic policy E1
```text
RULE(o,mask):
  if tight certified bound or no safe time: STOP
  if no nonempty verified: prioritize fast constructor or verified-capability direct
  if good partial with small D and adequate diverse candidates: direct-insert/repair
  if certified relaxation deficiency: change F or expand pool for cut types
  if ample budget and no progress local: direct/global/restart with target agenda
  if repeated engine success at target: extend compatible engine or try k+1
  if near-feasible oversize strip: crop/repair or refine
  otherwise choose eligible lane with cost-aware static allocation and diversity
```
Priority not fixed universally: threshold s_small (D normalized by target q), time thresholds based on observed startup/geometry cost, optional caps and fallback; compare static order/portfolio independent. No pre-deciding graph correction from scarce cut when global dominates. Settings have units and config manifest.
## 3. E2 adaptive selection
Maintain action-family estimates from observed outcomes (EWMA reward/cost; nonstationary because states differ). Reward aligned with certified improvement:
    ΔWA_reduction = (b_after−b_before)*A_kit.
At action level, action can only gain if its proposal actually increases fully verified n; when overlapping workers, attribution via event source and snapshot independent progress, not double count global improvement. For exploration, label per-action candidate gain relative to b_at_start and separate actual portfolio commit. End-to-end score still official WA then elapsed.
    r_a = ΔWA_reduction / max(cost_wall, ε_t)    (heuristic)
or expected gain for allocated τ, penalize resource costs. Do not use area/time ratio as official objective. Proxy progress d reduction/violations can guide selection with separately tagged reward; avoid rewarding invalid dense states as official. E2 simple UCB-style rank μ_a+c sqrt(log(1+T)/(1+n_a)) normalized and eligibility; no regret guarantee (context/censored rewards; nonstationary). Alternative contextual linear predictor over features×action, Thompson-like sampling if data enough. Exploration controlled budget and restart diversity; no online cross-test transfer until contest allows. Reset state per invocation by default. 
## 4. E3 decision model learned from traces
Question: for state o, action a and budget τ, what's probability of verified gain within τ and expected gain? Use supervised classification or discrete hazard:
    h_j(o,a)=P(T_gain in interval j | T_gain≥start j, o,a).
    S_j=Π_{l≤j}(1−h_l), P(T_gain≤t_j)=1−S_j.
For completed observed first gain interval j, likelihood S_{j−1}h_j; for right-censored observed through j (budget exhausted or policy early stop without verified gain), likelihood S_j. Negative log-likelihood sum; if censor informative due scheduling, conditional model with observed features/propensities or randomized matched exploration; don't encode unrun action as failure. Separate q_e for eventual gain size conditional event; regress/estimate E[Δn|event]. Estimate integration opportunity:
    score(o,a,τ) = A_kit * P_gain(τ) * E[Δn|gain,τ] − λ_t E[t] − λ_cpu cost − λ_mem risk,
with risk/units chosen via calibration; compare expected gain per allocated wall for modest actions, no claim optimal. Stop candidate if predicted gain small only heuristic plus remaining resources (not bound). If model lacks data or calibration, rule fallback.
Training examples from same saved runtime snapshot evaluated by randomized action under controlled τ; group features before action; collect timeout/invalid/error separate reasons. Family split train/calibration/holdout; no pose-level leakage across same test/family. Train lightweight trees/logistic hazard or small ranker, compare feature-only rule, static portfolio, best fixed. Calibrate probabilities on heldout calibration (Brier/log loss, reliability; not claim calibration without evidence), inference cost included. Policy action chosen on unseen instances evaluate end-to-end WA, validity, actual elapsed. No external LLM or GPU dependency mandated; possible CPU model inference. E4 online update of action stats invocation-local; not autonomous learning of solver geometry or safety. No online learning claim merely for adaptive heuristics.
## 5. Runtime and scheduler
Global absolute deadline T_limit=120s as contest, measured from process start externally, include parse, warmup, worker spawn/startup, IPC, geometry, candidate generation, graph, solving, validation, flush. Parent maintains verified bytes. Reserve R_finish from empirical startup/export/kill/check tails and safety; cannot set p99 until PC runner; use conservative initial configuration and measure max/quantiles with extreme shape count. Deadline_guard: remaining>=allocation+finish and result certification budget separately. Worker cooperative stop, parent hard kill/reap according to OS containment; server process not needed. If worker hangs, no blocking wait beyond kill reserve. Official stdout one JSON; dev logging cap, stderr if allowed. Empty layout known valid according to schema; timeout still failure, no guarantee until protocol.
Resources B_cpu total cores/tokens, M_mem cap. Sum allocations ≤ B_cpu, memory conservative estimates/caps. Count nested BLAS/backend workers, no hidden oversubscription. Parallel independent lanes vs shared single lane; benchmark same total wall, threads, memory. If verification parallel separate token; count cost. Avoid thread lock while validating; parent messages immutable; compare monotonic commit. Remote cloud/CI not representative of PC performance.
## 6. HPC design details
- Shape store local SoA arrays for transform batches, immutable. SIMD candidate transforms/AABB comparisons if profiling shows bottleneck; exact near-threshold path scalar robust. AVX/NEON feature detection, scalar parity. Avoid fast-math that invalidates proof.
- Dynamic index AABB tree or sparse grid enlarged for safe gap; index update revision, stale invalidation; all-pairs reference tests. Segment BVH optional narrowphase. Cache static relative angles exact, shape IDs/digest, gap; dynamic relation keyed precise placement/revision; bucket as hint only.
- Pose candidate stream, bounded reservoir/beam by diversity and score; don't fully materialize all orientations/contact pairs. Candidate exact dedup/near-duplicate heuristic separately tagged. Graph sparse adjacency or packed bitset ~M²/8 bytes if dense; unknown bitset separate or lazy cache. Cap by peak memory, no global prune claim if dropping vertices.
- On-demand conflict checks, clique partition time limits, incremental flow if P/F revisions compatible. Initial rebuild exact simple comparator; optimize only measured. Flow graph can be small despite pose count if clique reduction, but construction edge costs may dominate. 
- Cost instrumentation stage counts and wall/CPU/RSS; p50/p95/p99, cache hit rate, exact fallback, graph edges, finite nodes, verified gain. Reject "faster" claims based only on microbenchmark if same official endpoint unchanged; consider latency/tie. 
