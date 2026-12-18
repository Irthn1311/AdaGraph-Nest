# AdaGraph-Nest — Research archive and current design

**Current completed checkpoint:** [v0.6.1 — A0–A1](../experiments/V061/A0-A1/REPORT_VI.md), native audit, matched development experiments and movable warm-start PoC. See [team onboarding](../START_HERE.md) and [roadmap](../docs/09_ROADMAP.md). [R0.7 — Contract Repair & Integration Blueprint](r07/00_READ_FIRST.md) remains the foundational historical specification; implementation now lives in src/adagraph_nest/r07. Earlier artifacts retain their original scope.

| Phase | Material |
|---|---|
| P0 | [Prototype, code and evidence](pilots/p0/README.md) |
| P1 | [Stronger baseline and repair pilot](pilots/p1/README.md) |
| P2 | [Existing screening protocol](P2_PROTOCOL.md), [Sparrow adapter](P2_SPARROW.md) — root src is experimental |
| R0.1 | [Research foundation](r01/00_READ_FIRST.md) |
| R0.2 | [Spec and literature audit](r02/00_R02_READ_FIRST.md) |
| R0.3 | [Mechanism survey](r03/00_READ_FIRST.md), [previous independent reviews](r03/reviews/) |
| R0.4 | [System architecture](r04/00_READ_FIRST.md) |
| R0.5 | [Algorithm design](r05/00_READ_FIRST.md) |
| R0.6 | [Sol adjudication](r06/AdaGraph-Nest_R06_Sol_Cross_Review_and_R07_Decision_2026-12-17.md), [Astra A/B/C and audit](r07/context/R06/) |
| R0.7 | [Implementation blueprint](r07/00_READ_FIRST.md), [PC experiment plan](r07/07_PC_INTEGRATION_AND_EVIDENCE.md), [S1 draft](r07/08_S1_DRAFT_AND_COMPLIANCE.md) |

## System implementation and evidence

| Version | Evidence |
|---|---|
| v0.3 | [Integration](system-v03/EVIDENCE.md) |
| v0.4 | [Report](system-v04/REPORT_VI.md), [reproduction](system-v04/PUBLIC_REPRODUCE.md) |
| v0.5 | [Report](system-v05/REPORT_VI.md), [reproduction](system-v05/PUBLIC_REPRODUCE.md) |
| v0.6 | [Progress checkpoint](system-v06-progress/README_VI.md), full1000 paused |
| v0.6.1 (A0–A1) | [Report](../experiments/V061/A0-A1/REPORT_VI.md), [ledger](../experiments/V061/A0-A1/EXPERIMENT_LEDGER/README.md), [A2–A6 design](../experiments/V061/A0-A1/A2_A5_DESIGN.md) |
| v0.6.2 (A2) | In progress outside this completed checkpoint; [roadmap](../docs/09_ROADMAP.md), no new measured result asserted. |

## Historical evidence boundaries
P0/P1 used 12 training inputs, unequal budgets between graph and extra retry. R0.6 re-audited stored results; R0.7 repairs design contracts. At the R0.7 design checkpoint no new solver benchmark, official checker parity, learning results or validated 120s readiness were established. Later development and holdout evidence above uses the independent local verifier; official checker parity remains pending. Standalone engines may beat integrated approach; no novelty/contest performance claim.

## Publication scope
All authored research versions, prior reviews, contracts, planned fixtures, historical source and compact diagnostic artifacts are in this repository. Full handoff ZIPs and bulky raw/visual pilot outputs remain in the owner's saved files, exact SHA-256 identified by each pilot's ARCHIVE_NOTE and EVIDENCE_FILE_MANIFEST. Original official dataset contents, supplied organizer documents, installed dependencies and duplicate private ZIPs are not mirrored. Source provenance and external project links are retained. Never use this public research repository as a final contest repository without confirming organizer rules, allowed dependency use, and declaring AI/code provenance.
