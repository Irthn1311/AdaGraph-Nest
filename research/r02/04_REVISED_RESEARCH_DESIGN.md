# R0.2 — Revised design: AdaGraph-Nest (research architecture, not implementation)

## 1. Objective and invariants

Sheet S=[0,L]×[0,W], L=6000, W=1500 mm in official statement. Types i=1…m, demand q_i>0 per set, area a_i (shoelace for polygon, πr² for circle). Each selected item pose T=(θ,t_x,t_y), orientation-preserving rigid transform, no mirror. Minimum pairwise distance 1 mm; wall contact permitted. No physical contiguity requirement for a set. Define a **valid** subset with counts c_i. Then n=min_i floor(c_i/q_i). A candidate with c=[6,2,3], q=[2,1,1] has n=2, not n=3, despite surplus first and third types. The third complete kit requires one type-2 piece. A large area or high independent piece profit can fail to improve n.

WA=L*W−n*Σ_i q_i*a_i, minimize sum across instances. At valid output within one instance this is equivalent to maximizing n. Area upper bound U=floor(L*W/Σ_i q_i*a_i) is safe in exact arithmetic; round conservatively in code; avoid treating raster or dilation area as a proven bound. Additional geometric impossibility bounds require proof. Feasibility F(k): a layout for exactly k*q_i of each type exists. F(k) is monotonic (remove one full set); a heuristic failure to produce F(k) is not a certificate of false. Keep target k=n+1 usually; optionally jump to greater k with warm starts, controlled by remaining time.

State:
- certified incumbent I: fully valid complete kits, n_I, original geometry residuals and checker results; empty I valid fallback;
- working state W: may have excess counts or overlaps internally, never export directly;
- target k, missing demand d_i=max(0,k*q_i−c_i), c derived only from valid admitted pieces or explicitly labeled tentative stage;
- remaining wall-clock budget, state features, action history, per-action time and gains.
- Every accepted incumbent improves n or meets explicitly defined deterministic tie policy, and remains independent of risky search. Remove surplus valid pieces and assign set IDs by counts without requiring physical groups.

## 2. Design overview

```mermaid
flowchart TD
 A[Input and original geometry] --> B[Invariant checks and shape descriptors]
 B --> C[Target manager: k and quota deficits]
 C --> D[Baseline construction / valid incumbent]
 B --> E[Geometry kernels and candidate compiler]
 E --> F[Shape compatibility / periodic blocks]
 E --> G[Placement conflict / pocket graph]
 D --> H[Adaptive strategy controller]
 C --> H
 F --> H
 G --> H
 H --> J[Construct / compact / repair / restart]
 J --> K[Exact original-geometry validation]
 K -->|complete kits improved| D
 K -->|working partial| C
 D --> Z[Deadline-safe serialization]
```

Two graphs are distinct: (1) type-to-type compatibility and reusable geometrically tested relative poses; (2) instance-state graph of current placements, candidate admissions and overlapping blockers. Do not treat learned similarity as collision proof. Circle geometry remains analytic throughout official validation.

## 3. Candidate and graph layers

- Static shape descriptors: areas, aspect ratios, concavity, symmetry, feasible angle samples, hulls, edge/normal compatibility. Cached in process by geometric content for computation only; never cache test answers or dispatch by test file identity.
- Generate candidate relative transforms (edge contact, concave-pocket candidates, coarse rotations + refinement, lattice/multi-type configurations); validate exact individual poses and pair gaps. Candidate sets are finite approximations to a continuous problem; never claim exhaustive feasibility.
- Motif representation: tuple of counts per type, relative rigid poses, footprint, bounding box and allowed repeated transforms. Do not force a motif to match one full set. A repeated mixed-type pattern may have poor quota balance; select only legal residual counts while preserving ability to insert scarce types. Single items always remain available. Compare mixed patterns vs only identical-type vs no pattern; strong PackingSolver already has mixed patterns.
- Dynamic graph nodes: placed items b; feasible-in-container candidate poses p; pocket regions when available. Edge p–b indicates violation of 1 mm if b remains; edge p–p' indicates incompatibility; optional pocket association. Spatial index / broad-phase / surrogate clearance can prune; exact narrow-phase is authoritative. Limit candidates and reuse index, accounting preprocessing in runtime.

## 4. Deficit-conditioned repair (candidate hypothesis H1)

Do not repeat the simplistic rule "largest item is most useful." For target k, missing labels d. Prioritize candidates by deficit pressure, feasible-candidate scarcity, geometric clearance, predicted reinsertion cost and blocking-core size. Features are proxies, not probabilities until validated. For finite candidate pool P and affected placements B, a useful inner optimization representation:

- x_p ∈ {0,1}: admit pose p (including reinsertions of released items when modeled).
- z_b ∈ {0,1}: remove/release blocker b.
- x_p ≤ z_b for every detected blocker relation; x_p+x_p' ≤ 1 for conflicting candidates.
- At most one pose for each physical copy; count of retained type i plus selected new/reinserted type i ≤ k*q_i. For target-feasibility subproblem require equality for each i; if infeasible in candidate pool, solve partial target and measure deficit, not official score.
- Include all affected retained-item relationships or treat them as fixed obstacles; exact check after output. Optimizing a sampled pool is not proof of continuous global optimum.
- Secondary search utility: reduce weighted residual d, minimize number/cost of releases, preserve pockets. Select weights via dev data/frozen rules; actual reward is certified Δn. Negative one-step changes may be useful, but only working state changes.
- Joint releases and admissions: graph core around target pocket/candidate; release small connected neighborhood, attempt missing-type insertions jointly, reinsert released pieces, compact if needed. Increase depth when plateau and budget permit. Single admission can be strong; multi-admission alone not novel (GeoNest already).
- Safe architecture: B2/B3/B4 with identical backend and quotas first, change only prioritization to isolate effect; conflict-graph approach competes with plain geometric LNS as well as extra construction time.

## 5. Pattern-constrained construction (H2)

Given feasible motifs m with vector v_m, choose repeat counts y_m (integer), plus loose items u_i, with Σ_m v_mi*y_m + u_i ≤ k*q_i. Use deficit-weighted benefit and footprint heuristic, with alternative placements and boundary repair; area/footprint is not independent additive exact geometric proof. Geometry construction verifies every motif expansion and collisions with others; preserve all singleton choices. Optimize pattern decisions by compare target-conditioned vs ordinary occupancy-oriented/mixed periodic packing. Prior art in PackingSolver makes isolated periodic packing claim untenable; proposed question is whether demand-specific pattern choices help on this contest's family beyond contemporary mixed-type periodic and baseline selectors.

## 6. Controller (H3) — decision methods only if justified

Available actions: A0 restart baseline constructive search; A1 fast compaction; A2 shallow grounded repair; A3 joint core repair; A4 pattern exploration/placement; A5 deeper continuous refinement; A6 target adjustment. Action eligibility requires time and legal geometry. Context = target gap, missing-type distribution, candidate scarcity/clearance, remaining time, past elapsed costs and success, geometry complexity; no filename, hash or prebuilt layout retrieval.

Start with fixed schedule and simple state rule. Later compare time-aware adaptive large neighborhood search (ALNS), empirical per-action acceptance rates or contextual bandit. Estimate utility of action over a short episode: expected incremental certified sets (or explicitly separate proxy) divided by expected time, with a controlled exploration allowance. An action with zero immediate Δn may be necessary on multi-step sequence, so evaluate repair episodes and persistent working states. Do not claim calibrated success probabilities without held-out calibration and evidence. Compare against PackingSolver auto selector as end-to-end portfolio, as well as simple equal-time static control. Learned policy only if signal remains after matched-time rule control and independent generalization tests. No Gemini API, cloud model calls, LLM inference, or runtime network. Small local model is optional, not a premise; legal training/access pending. No GPU requirement assumed.

## 7. Kernel and time (H4)

Geometry front-end/back-end abstraction: original polygon and circle, rigid pose, AABB, distance/radius operations; candidate acceleration with spatial tree, collision proxies and optional NFP. Exact-validator and official checker parity are separate from approximate search. If Jagua/Sparrow or PackingSolver cannot represent exact original circles/gaps, carefully verified adapters or fallback needed; don't treat conservative polygonization as equality. Profile before optimizing SIMD, parallelism or GPU. Validate numerical error near 1 mm. No premature hardware assumptions.

Use monotonic clock. Hard deadline 120 s in official statement, exact process accounting TBD. Reserve empirically sized end budget to validate and serialize incumbent. No external runtime calls. Keep best certified incumbent from early stage; replace atomically or via controlled in-memory snapshot. Stop at a safely proved U (runtime tie-break); otherwise any early stopping policy must be tested for score/runtime tradeoff. Avoid forced 120s when no expected gain. If all search fails, empty valid list beats malformed output risk on validity, though WA identical to worst. All output sets should include every demanded type with correct multiplicity.

## 8. Hypotheses and research decision

| Hypothesis (not claim) | Falsifier | Primary comparator |
|---|---|---|
| H1 deficit-specific graph repair raises complete-kit count at equal time | no gain / losses across held-out, equal-time grounded controls | B2/B3/B4 + extra strong baseline search |
| H2 quota-aware selection of patterns improves beyond standard mixed periodic solver | tied/worse at equal time vs B1P periodic, single/mixed controls | B1P default/periodic; same construction backend |
| H3 state and time budget predict profitable choice of search action | static or built-in selector matches controller, gains explained by extra CPU | fixed schedule and PackingSolver selector |
| H4 geometry/cache optimization saves end-to-end time without breaking validity | no net speed/quality gain or checker mismatch | pinned correct geometry baseline, same CPU |
| Interaction H1×H2×H3 | component gains vanish on integration or only occur on dev | factorial targeted ablation + strongest end-to-end baseline |

This research plan intentionally allows rejecting any branch. Winning the contest with the strongest reliable combination is the engineering goal; distinct algorithmic contribution is conditional on evidence. No architectural lock-in before PC feasibility gate.
