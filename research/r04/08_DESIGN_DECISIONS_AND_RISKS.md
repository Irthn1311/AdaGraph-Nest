# Architecture decision records (ADR), audit thiết kế và rủi ro

## 1. Quyết định R0.4
Phân biệt design contract được chấp thuận làm basis của R0.5 với choice provisional; mọi thay đổi sau này cần migration/review, không freeze thuật toán.

| ID | Quyết định | Trạng thái | Lý do và điều kiện mở lại |
|---|---|---|---|
| ADR01 | Objective n/WA + official elapsed và hard validity | CONTRACT | Đề thi; chỉ chỉnh khi official clarification thay semantics |
| ADR02 | Six-principle charter, reuse mạnh không gate novelty | CONTRACT | Chủ dự án; giữ xuyên phase, trung thực nguồn |
| ADR03 | Common canonical input/pose/verified bytes | CONTRACT | Tích hợp đa engine, độc lập checker; frame anchor provisional |
| ADR04 | Parent supervisor, independent final verifier, rollback | CONTRACT về semantics | Biên process/IPC cụ thể pending platform & runner |
| ADR05 | X5 envelope; X1–4 profiles độc lập | DESIGN | Giữ comparator và không ép integration; revise theo G3 |
| ADR06 | Direct engine là candidate core, không bắt buộc custom | DESIGN | Evidence mạnh có thể reuse; backend chọn sau audit |
| ADR07 | Pattern breakable và quota-aware | DESIGN | Tránh khóa supply/topology; revisit motif effect |
| ADR08 | Graph đa loại, revision-scoped | CONTRACT | Không lẫn shape similarity, blocker, conflict; representation pending profiling |
| ADR09 | Flow relaxation, scope F/P, clique chứng nhận | DESIGN với soundness obligation | Không global claim; nếu chi phí cao, giữ reference hoặc route selectively |
| ADR10 | Separate build-from-b vs rescue k | CONTRACT | Tránh hindsight và sai đối chứng |
| ADR11 | Bounded archive, multiple state sources | DESIGN | Diversity/warm-start; evaluate memory and negative transfer |
| ADR12 | E0/E1 trước E2/E3 evaluation, không yêu cầu learned model | DESIGN | Không ngụ ý học online; policy variants remain independent |
| ADR13 | Modular monolith, optional subprocess external | DESIGN | Offline/safety; platform and profiling may revise |
| ADR14 | Matched budget validation; exploration lightweight | CONTRACT method | Không đặt tiêu chuẩn công bố lên initial screen |
| ADR15 | Không benchmark/build mới ở R0.4 | THIS_STAGE | User yêu cầu architecture + theory trước, PC later |
| ADR16 | Private design, public repo chưa thay đổi | THIS_STAGE | Không tự công bố sớm; user và BTC clarify repo timing |
| ADR17 | Registration parallel, no arbitrary scope cut | CONTRACT process | Chủ dự án, thời gian đo thực |
| ADR18 | Language, backend/version, exact numeric kernel, learning model, hardware allocation | OPEN | R0.5 + PC audit, không đoán |

## 2. Quay lại thiết kế ban đầu
| Ý tưởng R0.1/R0.2 | Vị trí R0.4 | Điều còn phải nghiên cứu |
|---|---|---|
| Target manager / kit completeness | L4, tệp 04 §3 | Certified strong bounds, target jumping |
| Geometric motif catalog | L2/D1, tệp 04 | Pattern inventory, breakability, edge fit, reuse |
| Global backbone | D2/D3 standalone and core candidate | Direct backend stronger than P0, exact kit semantics |
| Graph-assisted repair | L2 + D4/D5 | Release coupling, quota deficit, valid clique/flow, finite exact |
| Compaction | D3/D6 & working refinement | Geometry safe, increase future n vs compact proxy |
| Learned decision policy | L5 E0–E4 | Cost-aware routing, offline holdout, no reliance on learned validity |
| Spatial/hardware optimization | L1/F | True speed and memory on PC, exact parity |
| Multi-state portfolio/alternatives | X1–X5 profiles/archive | Transfer vs independent, strong comparator |
| Falsification plan | G0–G4, ledger | Test scope, negative evidence, no artificial gates |
Không bỏ trục R0.3 A–F. Cái thay đổi: không đặt graph ở trung tâm bắt buộc; core có thể direct hoặc integrated có điều kiện. Compaction giữ cả explicit action và internal engine refine. Motif không phải rigid compulsory pattern. Khả năng phối hợp là hypothesis cần đo.

## 3. Evidence ledger hiện có, không thổi phồng
Nguồn: P0/P1 artifacts và source audit, Astra cross-review, R0.2/3. P0 khảo sát 12 instances đã tái sử dụng, greedy 184 bộ tổng, portfolio 193. P1 bảng 12 cũ: B1 hybrid P0+Sparrow 208, G graph 209, E extra Sparrow 209. G/E tổng WA 29.851061 m² so 30.089326 m², 1 win/10 ties/1 loss; so sánh dấu đổi nếu bỏ 017, budget chưa matched. Không suy tổng n tương đương tổng WA qua instances có A_kit khác. Cả single và joint đạt 13 trên 017; single có thể release tới 2 blockers, chưa tách causal mechanism. Boundary artifact khoảng 0.54 mm mỗi wall ở backend đã khảo sát. 88.9% fill-only time ở raw b (phân tích hậu nghiệm, không dùng b tương lai làm feature). Chưa có official checker validation và heldout parity. Những kết quả này là exploratory signals, không đủ kết luận G tốt hơn E, không đủ bác bỏ mọi joint repair.

R0.3 cận nở half-gap cho phép shrink một đơn vị ở 4/12 trong phạm vi proof cũ; chưa tight so final pilot. Phạm vi chứng minh geometric ideal vs double phải được cập nhật theo reconstructed rigid geometry, tolerance và interval bounds. Tái sử dụng làm candidate bound, không tuyên bố solver sớm optimal.

R0.4 không thêm dataset, không chạy solver/CI, không re-score, không claim performance. Ledger giả thuyết mới là plan, không phải evidence độc lập.

## 4. Rủi ro và hành động
| Rủi ro | Hậu quả | Giảm thiểu/trigger |
|---|---|---|
| Validator khác checker | Layout valid nội bộ nhưng official n=0 | Best-fit rigid theo spec, high precision/slack, official checker khi có, fixtures adversarial, fail closed |
| Pair graph false conflict hoặc hidden conflict | Prune mất nghiệm hoặc accept invalid | Exact witnesses, unknown status, scope; final verify |
| Flow report vượt phạm vi | Loại target toàn cục sai | certificate F/P digest; proof; no global hard prune |
| Search proxy lệch objective | Compact/area cao nhưng thiếu kit | Target quota, official output only; measure ΔWA |
| Strong backend không support circles/gap/multiplicity | Adapter mismatch, giảm mật độ hoặc sai | Capability audit, conservative approximate with measured loss, alternate engines |
| Over-integration | Latency, resource contention | standalone profiles, ablation, optional selective routing, measured CPU caps |
| Deadline measured sai | Timeout lost test | external harness startup→exit, finish reserve, kill/reap, checker clarity |
| Learned policy overfit | Worse heldout, fake confidence | family split, best fixed baseline, censored labels, rule fallback |
| Dataset family leakage | Overstate research value | holdout separate, no filename/hash layout shortcuts |
| License/contest reuse | Noncompliance | source ledger, BTC clarification, clean final repo, disclosures |
| User registration/time admin | Missing contest entry | Parallel dossier; not excuse for arbitration of science |
| PC differs from hosted CI | Invalid runtime/value conclusions | G1–G4 actual laptop/PC + judge-like environment |
| Scope creep while writing research docs | Delay real design | R0.5 mechanism specification next, no random repeated surveys; prepare coding workstreams |

## 5. Source handoff and provenance
All source references are inherited and traceable, not new web retrieval in R0.4.
- Official: provided "02 - Đề thi IT Hackathon 2026.docx" (official_text extraction; geometry, limits, data, scoring), "The_le_cuoc_thi_IT_Hackathon_2026.docx" (Điều 9,10,15,22), "01 - Hồ sơ đăng ký IT Hackathon.doc".
- Root R0.1: 01_PROBLEM_FORMULATION, 02_LITERATURE_SURVEY, 03_COMPETING_ARCHITECTURES, 04_DATA_AND_EVIDENCE, 06_HYPOTHESES, 07_UNIFIED_ALGORITHM, 08_SYSTEM_DESIGN, 09_EVALUATION_PROTOCOL.
- R0.2: 01_OFFICIAL_SPEC_AUDIT, 02_DEEP_PAPER_NOTES, 03_PRIOR_ART_AND_BASELINE_MATRIX, 04_REVISED_RESEARCH_DESIGN, 05_FALSIFICATION_AND_HANDOFF, 06_SOURCE_REGISTER.
- R0.3: 02_A_GEOMETRY_F_HPC, 03_B_CONSTRUCTION_PATTERNS, 04_C_GRAPH_D_OPTIMIZATION, 05_E_ADAPTIVE_INTELLIGENCE, 06_INTERACTION_AND_ARCHITECTURE_OPTIONS, 07_EVIDENCE_PLAN_AND_REGISTRATION, 08_SOURCE_REGISTER (33 nguồn với scope M/A/D/T/X), CLAIM_LEDGER.csv. R0.4 does not upgrade scopes.
- Prior bundle: AdaGraph-Nest_R03_Deep_Mechanism_Survey_2026-12-17.zip, Library ID libfile_02c3779f242c8191a50753e2ef5923da.
- Cross review: AdaGraph-Nest_R03_Sol_Cross_Review_and_Contest_Decision_2026-12-17.md, Library ID libfile_e394147adafc8191994a36c25068d768; Astra return ASTRA_ABC_REVIEW_FOR_SOL.zip.
- P1: AdaGraph-Nest_P1_Handoff_2026-12-17.zip, P1 report and metrics. P0: AdaGraph-Nest_P0_Handoff_2026-12-17.zip.

R0.4 includes the prior R0.3 source register and claim ledger as read-only pointers in SOURCE_CONTEXT for portable reference, with original caveats and dates. They are not fresh audit results.
