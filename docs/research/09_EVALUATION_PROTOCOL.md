# 09 — Evaluation: đâu là bằng chứng đáng tin?

## Câu trả lời thẳng
CI chứng minh một phần khả năng build/test/reproduce; không xác nhận solver mạnh, không chứng minh parity official checker, không đại diện CPU thật, không chứng minh tổng quát hóa. 12 train reused là pilot, không làm benchmark cuối. Chúng ta cần hai đường bằng chứng độc lập: correctness và performance.

## Stage A — Correctness trước hiệu năng
A0 confirm rules/checker, output format, resource limits. Pin input manifest, checker/version and commands.
A1 geometry unit tests: 2 polygons at distance exactly 1, δ±ε, vertices near collinear, crossing/containment, concave pocket, grazing wall, circle-circle and circle-poly, invalid reflection, duplicate copy, insufficient quantity, out-of-bounds, extreme coords, zero/NaN, malformed output. Assert independent validator and official checker agreement if available; test both expected pass and expected fail. No official checker = explicitly state parity unknown.
A2 metamorphic (kiểm thử biến hình): translation all shapes + container accordingly, permitted rotation identities, permuting identical copies/types with preserved IDs, serialize→parse→reconstruct vertices, compare cache on/off. Use small brute/analytic fixtures; exact candidate optimizer only certifies discrete set.
A3 end-to-end interruption: kill process during startup/search/repair/validation/export; last verified incumbent remains, no truncated JSON; deadline excludes no hidden component. Windows paths/locale, Linux runner, resource leak.
A4 stress randomized valid simple polygons and gap boundary with cross-validator checks. Record smallest repro for mismatch. No official invalid accepted.

## Stage B — Screening (fast and not over-bureaucratic)
20–30 dev independent from 12 historical; families split. First establish one worker, seed 555 or documented equivalent, actual budgets 15s/30s. Compare B0, B1, B1F if available. Then motif/no motif, harvest/direct/single, joint, same-time extra B1, fixed router. Quick screen for signal on representative data, not universal claims. Use controlled subset of candidate arms rather than all factorial combos. Keep output per instance and raw resource data. No CI timing as scientific benchmark.

## Stage C — Paired held-out confirmation
50–100 or more separately locked train instances by family; after design frozen, compare baseline strongest vs candidate and selected ablations with same CPU/memory/thread limit, runtime environment, outer clocks. Budgets 30/60/120s end-to-end (only use 120 if confirmed); additional 115s internal search not a distinct official budget if validates/exports in reserve. Repeat at least 3 paired seeds (e.g. 555,556,557) as feasible, randomize run order to account heat/caches, same CPU affinity/governor, no background load if possible. Report actual runtime including failed workers, not just solver duration. If workload huge, staged heldout first then scale; do not tune using those results. If a revision needed, define new fresh test.

Primary per instance and seed:
- V ∈ {0,1}, valid complete sets n, WA_mm²=9e6−n*A_set, U. Invalid assigned official penalty if known; otherwise report invalid rate and conservative failure separate, never omit.
- Compare paired Δn and ΔWA, counts W/T/L by n then runtime if confirmed; median/mean per-instance delta, distribution/tails and total WA with units. If official aggregate unknown, report sums descriptively, no claim different scoring.
- Anytime valid n(t) at time checkpoints, time-to-first, time-to-best. If timeout, retain last valid if produced; timeouts without valid output recorded as failure/censored, not removed.
- CI/bootstrapped paired interval by instance/family preserving multiple seeds (avoid pseudoreplication); report sample size and uncertainty. A few wins on one family do not prove general advantage. Use effect size/practical significance not just p-value.
- Peak RSS, CPU time, runtime overhead, timeouts, geom calls, graph build time, cache and router overhead.
- λ: compare equal budgets and resources; separately compare speed at matched valid n target. Do not reward long search only because it ran longer.

## Arm matrix (same base engine)
| Arm | Purpose |
|---|---|
| B0 fast constructive | fallback |
| B1 global-only (best allowed adapted) | strong reference |
| B1F direct fixed sheet or warm start | isolate target management |
| B1 + extra global equal cost | counterfactual for repair |
| B1 + direct-only | cheap insert |
| B1 + direct/single | simplest useful repair |
| B1 + bounded random LNS | generic neighborhood |
| B1 + joint graph | incremental joint signal |
| B1 + motif-assisted seed | isolate motif |
| full hybrid fixed schedule | control complexity |
| full hybrid rule/adaptive | controller effect |
Run paired comparisons only as earlier stage supports. Equalize outer deadline instead of relying on nominal operator cap. Exact small subproblem and learned controller only after evidence.

## Stage D — Generalization and real contest dry run
Run official sample/known checker, hidden test never tuned. Mixed synthetic circle/large count and out-of-distribution shape families. ESICUP continuous rotation subset as separate strip metric, not contest. Run final selected version on evaluation-like environment, full command with no internet, cold process, expected input/output, repeated randomized dimensions as legal. Document reproducibility (code SHA, lockfiles, seeds, run command, CSV, layouts, validator logs and hardware). If rule unclear, maintain compliance evidence and ask organizer before submission.

## Evidence ladder / go-no-go
**E0** builds; **E1** unit/regression; **E2** local validator plus synthetic; **E3** paired dev improvement; **E4** independent heldout equal budget and official checker parity; **E5** final platform/competition. P0/P1 at E2 and exploratory E3-like only, no E4. No ranking or guarantees. Pick version with high validity and heldout practical gain. If graph not better than single, remove joint; if full hybrid slower/worse than global, use global; if rule not allowed, switch compliant baseline and re-evaluate. Target robust not maximally complex.
