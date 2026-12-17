# Sol's current position — for cross-review only

This memo summarizes the design author's position, not a neutral result. We want Astra to challenge it after independent A and B. No claim of proved novelty or improvement.

## Position as of R0.2
1. Optimize the actual contest WA via complete-kit count n rather than sum of independent piece area. Fixed target k with bounded quantity caps and certified output is an attractive reduction. Heuristic failure not infeasibility.
2. Strong search should remain a first-class baseline and fallback. Sparrow adapted as fixed-target strip fit is one comparator but not the sole one. PackingSolver documentation is close: fixed-bin feasibility, irregular knapsack, mixed periodic blocks, max spaces, local/warm start, auto selector. Need pinned release tests and official eligibility; docs not proof.
3. Deficit-aware local repair potential: describe missing type counts and candidate scarcity; generate poses, dynamic blockers/pockets, choose release/reinsert. Joint admissions exist in GeoNest and single already won the showcased pilot; joint graph optional, not a must.
4. Pattern reuse potential: geometry-compatible motifs can be mixed and counts selected relative to target. Current literature/solver already contains multi-shape periodic packing. Research question is whether strict demand and state-specific choices help this task, not novelty for motifs.
5. Time-aware choice of existing operators: start static/rule; ALNS or contextual bandit if real signal; learned/GNN/RL only if it beats simple matched-time alternatives under legal offline use. ML not mandatory. Distinguish feedback/adaptation from learning model weights.
6. Use independent original-shape validation, certified complete-set incumbent, exact enough robust f64 predicates, time buffer and fail-safe. Geometry tolerances and authoritative official checker support not established. Actual geometry backend and C++/Rust/Python split not finalized.
7. Evaluate using realistic whole-pipeline wall cap and resource parity. Train families and heldout split, purposeful sample for discovery vs independent assessment, compare strongest permitted solver, take measured invalid/timeout and score seriously. CI not performance evidence.
8. Research only until user PC transition. Any claim/algorithm abandoned if no gain. No requirement for new research paper; contest gain primary.

## Fragile assumptions to challenge
- Is target loop superior to direct complete-kit optimization or a demand-feasible constructive search? Could monotonicity of true feasibility lead to misleading target behavior under heuristics? Need anytime search with correct incumbent policy.
- Does strict kit objective actually add research challenge beyond capped multiplicities and fixed-target native solver? Are there demand/assortment methods precluding a novelty claim?
- What is the best direct baseline: native PackingSolver, Sparrow, another solver, or a different formulation? Are continuous rotations and exact circles/spacing supported in same mode at relevant scale? Are constraints and licenses legal?
- Could pattern preprocessing dominate small per-test runtime/robustness, harm geometry choices, or be optimized within existing periodic solver? Does group scoring bias rare shapes or obstruct insertion? Are motifs redundant?
- How expensive is conflict graph construction and geometry distance queries vs direct search? Does blocker compilation/release/reinsertion pay off only in narrow regime? Are dynamic graphs stale/costly? What is the fair single/joint baseline?
- Controller reward n is sparse, time horizon 120s, few episodes; learned predictions could be unidentifiable, uncalibrated or overfit. Could fixed solver schedule be enough? Adaptive rules themselves costs and poor action credit assignment.
- Exact feasibility of finite candidate subproblem is not global continuous feasibility. Circle approximation is not exact geometry. Are conservative margins too pessimistic or numerical checks too permissive? What certifies output on official checker?
- Given unknown PC, contest CPU and deadline accounting, is modular integration too heavy? Where should hot path run? Native geometry alternatives and wrappers? Are final-round extensions influencing v0.2 prematurely?
- P1 pilot result is weak causal evidence; no isolated or integrated treatment established, same aggregate count and nonmatched times. No claim that graph solves a case a baseline cannot. What should be retained beyond diagnostics?
- Some recent literature only examined through index summaries. Verify authors, task and exact method; look for contradictory or newer work. No absence-of-evidence novelty claim.

## Sol's tentative decision table (not validated)
| Component | Current inclination | Condition to change |
|---|---|---|
| strong baseline / exact count target | keep as important baseline | replace with stronger legal direct count solver |
| geometry validator and deadline | must have | improve with official checker parity, legal equivalent |
| deficit-specific priorities | test | drop or simplify if no equal-time certified WA improvement |
| explicit graph/joint repair | optional | drop if single or continued baseline is equally good |
| mixed patterns | test only against strong native periodic | drop if unnecessary or overhead |
| adaptive controller | static/rule first | defer if static portfolio works |
| GNN/RL/deep learning | defer | consider only with heldout evidence, training/time legality |
| research novelty | hold | only claim after literature verification and causal signal |

Sol's prior is not an authority. Astra should choose independently, explicitly explain differing judgments, and propose a coherent alternative if justified.
