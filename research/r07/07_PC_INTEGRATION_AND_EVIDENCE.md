# 07 — PC Integration & Evidence Plan
## 1. First PC session
Inventory OS, CPU actual cores/threads, RAM/RSS limits, disk, compiler/toolchain, GPU if relevant, installed languages and offline cache; contest runner OS/invocation/timeout/sink, caps/parallel rights/official checker. No assume PC/CI equals judge. Dataset version/hash; 12 known inputs dev only. Pin binary version/commit/build args/license/dependencies, actual capability flags UNKNOWN initially. User controls publication (existing public AdaGraph-Nest research vs final repo rules distinct). Private worktree/branches after PC; offline reproduce.
## 2. Module implementation topology (proposed, not created)
```text
contracts/            schemas and fixtures
core/{problem,geometry,state,supervisor}/
reference/verifier/   independent reference
engines/{d0,d1,d2,d3,d4,d5,d6}/
adapters/             pinned external binary capabilities, license
policy/{e0,e1,e2,e3,e4}/
runner/               official sink + benchmark harness
tests/{fixtures,parity,stress}/
research/             design and evidence, private if required
viewer/               user diagnostics, separate judge executable
docs/{provenance,registration,release}/
```
Python reference/harness efficient for development; native Rust/C++ candidates for geometry/graph/HPC not locked. Coarse batched arrays, no expensive per-pair Python/native boundary if profiling warrants. One canonical ABI/schema, external binary supervised process/IPC if isolation; native threads only safe stop and resource caps. No mandatory microservices.
| W | Deliverables | Dependencies | Acceptance |
|---|---|---|---|
| W0 | parser/schema/writer/score/policy IDs | R07 | order/quota/encoding |
| W1 | verifier, reference geometry, search kernel | W0 | T01–05/T15/T23–26; official parity pending |
| W2 | archive/transfer/target/supervisor | W0 | T10/T13/T20/T22/T27–29 |
| W3 | D0 vector, D1 motifs/lattice, rules | W0/W1 contract | T07 and independent profiles |
| W4 | D2/D3 adapters and probes | W0/W2 contract | T06/T12/T21; rights/binary |
| W5 | candidate, blockers, clique/flow/SCC | W0/W1/W2 | T08/09/16/17/18/30, tiny oracle |
| W6 | D4,D5,D6 | W2/W5; D6 independent W1 | T10/11/19, scope & quota |
| W7 | E0–E4, HPC | W2/W8 contract | T14, mask, timing |
| W8 | runner/metric ledger/dataset | W0/W2 | replay metadata, failure timing |
| W9 | S1, provenance, viewer/demo | independent; validated bytes W1 | honest labels, separate checker |
W0/W1/W2/W4/W8 early in parallel once schema agreed. W3/W5/W6 against mocks/reference then real. D0,D2,D3,D6 full standalone while S1 in parallel, D1 early, graph/repair matched states, policies actual traces. Not scope cut, stage to learn. Rapid AI-assisted integration, distinct worktree/file ownership and interface version; don't write same file concurrently. Keep baseline tags unchanged and feature flags, no assumption speed or arbitrary days. 
 
## 3. Evidence phases
G0 correctness: T01–T30 fixtures, official parity whenever available, tiny graph exhaustive truth, fault injection. Passing tests not full proof; actual native adapter capability/version, circles/edge equality/near degeneration.
G1 discovery: real-scale diverse dev input; shorter e.g. 15/30s screens plus nominal 120s trial per primary engine after harness ready. 20–30 inputs illustrative, use profiling set plan, not mandatory limit. P0/P1 known 12 dev, new families/circle/mixed and large counts. Exploratory not publish-level; D0,D2,D3,D6 full standalone, D1 early; D2/D3 with/without D0. Strong eligible baseline may become core.
G2 mechanism: identical saved F/P/k and budgets; initial creation cost separate then end-to-end. Graph × repair factorial, D4 shallow 0/1/N movers independent admission count, D5 keep/replace, SCC force-edge oracle, motif, cross-target seed/cold/retry, extra original engine time. Same continuation policy, no 017 as holdout. contracts/experiments.csv.
G3 system validation: freeze calibrated configs, seed list/groups predeclare; same hardware/caps/wall; sharing×policy 2×2. Sample 50–100 ×3 seeds illustrative, adjust to variance/resources/data, not hard gate. Family/content cluster holdout prevents near-duplicate leakage; tuning after seeing heldout requires new holdout. Seed repeated where comparable, engine RNG not identical. Deployment may single run, report distributions.
G4 judge-like 120s actual full invocation with official checker if available, offline, exact output, stress/hang/long-tail memory, no leaked children; representative hardware if available else state PC gap. CI only regression/portability. G5 optional product validation and final packaging when added final requirement known.
## 4. Metrics & comparisons
Primary valid fraction, invalid/timeout failures (conservative WA=LW), sum WA, per-test n/raw WA, paired delta and W/T/L with official tolerance, runtime tiebreak. Secondary time-to-first/best, commit trajectory, gap/wall minima model, each stage wall cpu RSS, graph build/query counts, certificates, transfer overhead, censor. Separate local best from official. Start invocation incl startup/deps/parse, discovery/caches/IPC/verify/serialize/output/reap. Identical wall/CPU/RAM across compared arms; child subbudget not full time; cache cold/warm policy, order block/randomization, PC thermal/load recorded. No concurrent competing tests if isolated perf measured. 
Raw paired vector and uncertainty (bootstrap clustered by input family or paired intervals with limitations); leave-one-family-out sensitivity, not 2/3 seeds = statistical proof. Rare family benefit may justify routing, test later on untouched data. No arbitrary threshold to discard entire research; adopt more powerful baseline and retain meaningful extensions. Record negatives, missing reasons. Artifact manifest dataset/config/seed/binary hash/command/caps/OS/toolchain, output bytes/token, raw traces and official response. 
## 5. Readiness
Design readiness (this document) != production readiness. Build independent baseline end-to-end while all lanes built, not only MVP. Gate P contracts/verify/scope/commit, Gate A actual adapter version and eligibility, Gate E benchmark/heldout/judge-like 120s measured, Gate R official protocol/rights/provenance cleared and final added task integrated. Unapproved-for-submission components may be private research comparators only as rights allow. Missing checker/hardware report limits. S1 proceeds before final performance, with truthful scope.
