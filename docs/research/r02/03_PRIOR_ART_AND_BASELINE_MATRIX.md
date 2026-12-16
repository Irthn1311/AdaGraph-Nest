# R0.2 — Prior art, transfer boundaries and comparative baselines

2026-12-17 | Draft research protocol; no solver or benchmark performed.

## Matrix

Legend: Y = explicitly supported in sources consulted; P = related but different task or partial evidence; ? = not established; N = task restriction differs, not an assertion about all possible variants.

| System / evidence | Native problem | Free rotation | Geometric distance / collision | Repeated mixed blocks | Conflict-driven repair | Fixed items / warm start | Online resource allocation | Complete-kit objective |
|---|---|---|---|---|---|---|---|---|
| Sparrow / paper v4 | Strip packing, minimize length given all copies | Y | Y, jagua geometry + separation | ? | Y, dynamic collision weights | P, warm configurations; fixed item API not established here | P, exploration/compression | P, fixed target k adapts naturally |
| Jagua / accepted paper | Collision detection engine | Y | Y | N | P, collision queries | Y, static/dynamic hazards | N | N |
| PackingSolver / online technical docs | Irregular feasibility, knapsack, cutting objectives | Y, mode-dependent | Y, verify exact spacing in pinned release | Y, periodic mixed-type blocks | Y, local search/disruption | Y for local search warm starts; precise lock interface TBD | Y, automatic selector/portfolio | P, feasibility with kq exact copies |
| GeoNest / indexed paper | Fixed circular container irregular knapsack | ? exact implementation | Y, geometric grounding | ? | Y, pocket/blocker/admitted-item LNS | Y, fixed-item subproblem | P, action scoring learned | N as published objective; joint admissions already present |
| Shadoks / primary paper | Fixed convex container, value maximization | N, translations only | P, contest-specific | Y, slates with relative orientations fixed | Y, fill/dig | P, retain unaffected pieces | P, computational budgets | N |
| Smart Nesting / primary paper | Sheet assignment + irregular arrangement | P | P, learned cost then actual nesting | P, sheet groups not periodic pattern | ? | ? | P, learned constructive grouping | N |
| Vision-based hybrid / primary paper | RL-assisted irregular nesting | P, tested discrete orientations | P, geometry backend | ? | ? | ? | P, policy chooses orientation | N |
| Pack-o-Transformer / indexed excerpts | Unconstrained irregular packing; learned pose policy | P, angular bins | Y, boundary features; exact final guarantees not established here | ? | ? | ? | P, learned policy | N |
| Costa / bibliographic record | Periodic nesting of one irregular shape | P | P | P, single type | ? | ? | ? | N |
| Nielsen et al. / abstracts | Repeating patterns for multiple irregular shapes | P | P | Y | ? | ? | ? | N |
| Song & Bennell; Del Valle et al. / indexed abstracts | Order/grouping and cutting stock; knapsack pattern generation | P | P | P, pattern selection with demand | P | ? | ? | P, demand constraints, not same single-sheet objective |

This is a map of the sources inspected, **not** an exhaustive negative novelty proof. The strongest comparator is now PackingSolver for its documented capabilities; verify implementation in a pinned version before claiming any capability is absent or superior. Search of recent works must continue locally when PDFs and code are accessible.

## Problem-alignment matters more than published occupancy

Given demand q_i per complete set, choose target k with exactly k*q_i copies of each type. A backend solving fixed-target feasibility for those copies is a direct competitor. Minimize strip length with fixed width W, then require resulting length ≤ L, respecting original distance and rotations. A knapsack backend with positive per-copy profit and a finite cap k*q_i for every type reaches the sum of all item profits iff all demanded copies are present. Partial knapsack profit is not the contest score. Trim counts to identical complete sets after exact validation. Feasibility search failure is not proof of infeasibility.

### Baselines to implement on the PC (not now)
| ID | Purpose | Algorithm and adapter | Critical parity condition |
|---|---|---|---|
| B0 | Safe native fallback / sanity | deterministic multi-start constructive placement; a few orientations plus circles; return certified kits | same geometry, final validation and time |
| B1S | Strong continuous baseline | Sparrow adapted to target k copies, fit strip into L×W; use native gap support or proven exact adapter | orientation, circles, gap, rectangle, target count; never silently polygonize circles as exact |
| B1SF | Warm-start/fixed obstacle baseline | Sparrow-derived fixed-item separation/repair if genuinely supported | distinguish original from own adaptation; omit if infeasible to implement |
| B1P | Direct state-of-practice baseline | pinned PackingSolver irregular native feasibility, capped target copies | verify polygons/circles, continuous rotations and gap in actual binary |
| B1PK | Alternative partial constructor | PackingSolver knapsack with capped counts; positive profits; valid subset trim; same outer target search | equal time incl. adapter and exact check |
| B1P-default | Portfolio control | documented automatic algorithm selection enabled, if available | same total CPUs, full wall time |
| B1P-periodic | Motif control | documented periodic/mixed-block search, default vs disabled/forced if supported | verify version-specific options, cap and expansion |
| B2 | Generic repair | same initial state, random/geometric destruction then fixed-target reinsertion | match neighborhood size and elapsed time |
| B3 | Strong grounded repair | pocket membership + blocker core + single- and multi-admission, inspired by GeoNest (not reproduction) | preserve same quota, compare matched costs; do not label as GeoNest official result |
| B4 | Alternative replacement | fill/dig + feasible conflict candidates, Shadoks-inspired, quota-aware | continuous rotation and exact checker |
| C | AdaGraph-Nest R0.2 concept | deficit-conditioned proposals + geometry/pattern + cost-aware scheduling | compare to *strongest* eligible baseline, not just B0 |

Third-party software use conditioned on contest rules and OSS licenses. If no external full solver allowed, still compare offline for research but do not submit it. If APIs/modes unsupported, record incompatibility and choose best legitimate comparable adapter; never handicap a baseline to prove C.

## What would and would not count as contribution

- Graph for interactions **alone**: already established in Shadoks, GeoNest, GNN packing. Dynamic collision data structure already in Jagua.
- Hybrid heuristic + ML **alone**: many papers. A generic router is not new.
- Mixed-type periodic patterns **alone**: explicit PackingSolver capability; older literature also considers repeated multi-shape patterns. Comparing only to Sparrow is insufficient.
- LNS, fixed-item warm-start, disruption, multi-admission **alone**: prior art. Repair should be tested against geometric grounded repair, not random-only.
- Potential research question: in a single rectangular sheet with strict proportional complete-kit objective, how much does the *state-dependent deficit* improve choosing new candidates, releasing blockers and scheduling construction/repair versus strong equal-time competitors? Interaction of quota-constrained pattern selection and exact geometry is a hypothesis, not a priority claim.
- Valuable engineering result even without novelty: legal robust output, fail-safe deadline, contest objective optimized against best permitted baseline, auditable experiment.
