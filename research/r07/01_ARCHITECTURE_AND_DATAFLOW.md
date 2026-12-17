# 01 — Kiến trúc toàn hệ AdaGraph-Nest

## 1. Lát cắt theo sáu trục (giữ hướng ban đầu)
| Trục | Trách nhiệm | Cơ chế giữ |
|---|---|---|
| A Geometry | Biểu diễn vector, domain, candidate, predicate | NFP/contact, cell, AABB, exact-ish robust, circle |
| B Construction | Bố trí có quota và mẫu mềm | D0 contact, D1 motif/lattice, beam, RCL, rule key |
| C Graph | Quan hệ xung đột/capacity quan sát được | blocker, clique partition, flow, residual SCC, lazy edges |
| D Optimization | Tối ưu global/local và target | D2 direct, D3 strip, D4 repair, D5 finite, D6 continuous |
| E Adaptive intelligence | Chọn engine, state, mức đích, parameter | E0 static, E1 rule, E2 bandit, E3 learned survival/rank, E4 reset-online |
| F HPC | Budget, data locality, cost | index, SIMD, cache, CPU/RAM, single writer & validation |
Core ngoài sáu trục gồm parser, verifier, state archive, supervisor, trace và harness; Product viewer riêng. A/F có thể cải thiện mọi engine, không bắt D2/D3 sử dụng nội bộ A/C của ta. Graph là một mô hình có ích khi candidate cạnh tranh tài nguyên, không phải mọi mảnh buộc biến thành node toàn cục.

## 2. Dataflow
```mermaid
flowchart TD
  I[Official JSON] --> P[Canonical problem]
  P --> V[Independent verifier]
  P --> A[Geometry / candidate services]
  P --> M[Target manager]
  subgraph W[Worker lanes; immutable contexts]
    D0[D0 Contact] --- D1[D1 Pattern]
    D2[D2 Fixed-sheet]
    D3[D3 Strip]
    D4[D4 Repair] --- D5[D5 Finite graph]
    D6[D6 Continuous]
  end
  A --> W
  M --> S[Supervisor / dispatch]
  E[Policy E0-E4] --> S
  S --> W
  W --> R[Working archive / scoped evidence]
  R --> M
  R --> E
  R --> W
  R --> T[Selected candidate, trim, serialize]
  T --> V
  V --> B[Single-writer verified incumbent]
  B --> M
  B --> O[Final exact verified bytes]
  S --> O
  R --> L[Telemetry]
  V --> L
  S --> L
```
Mũi tên R→W chỉ là trao đổi canonical layout/metadata theo capability, không chia mutating internal solver state. L chỉ được ghi nội bộ/harness riêng; không in lẫn stdout official. Không network lúc run, không định tuyến theo ID/hash nhận diện test. Digest chỉ identity, chống stale và reproducibility, không feature/N lookup. No test-precomputed layout. Viewer nhận bản đã kiểm và provenance, không thay validator hay thay output.

## 3. Module ownership (registry machine-readable ở contracts/modules.csv)
- Core P: W0 parser input, immutable problem, serialization contract & score. W1 verifier có geometry reference riêng, còn search kernel được optimize. W2 archive, target, monotonic commit, dispatch/drain/finalize.
- D0 và D1 (W3) chạy standalone hoặc dùng geometry/motif pool. D2/D3 (W4) là adapters, đầu ra canonical chỉ sau transform, capability/version pin riêng. Không có backend nào được đặc quyền gọi 120s riêng.
- W5 sinh candidate, local graph, conflict/capacity proofs; W6 D4/D5/D6. W5/W6 có thể phát triển against state mock, sau merge phải dùng geometry real. D6 standalone full target không phụ thuộc D4.
- W7 E0–E4 + HPC, W8 harness/instrumentation; W9 viewer, S1, demo/provenance. W8 shared timing/metric spec dùng ngay từ baseline.
- Một process cha duy nhất có quyền commit & output; worker bất đồng bộ chỉ đề xuất. Chặn memory queue; nếu verifier native hang, có thể dùng subprocess verifier do parent supervise (certificate tied bytes), không chờ vô hạn.

## 4. Profiles (không khóa winner)
| Profile | Enabled / tested alone | Câu hỏi |
|---|---|---|
| C0 | D0 full budget | Contact geometry baseline, không motif |
| C1 | D0+D1 or D1 with singles fallback | Mẫu mềm có lợi khi tính cả discovery? |
| C2 | D2 full budget | Direct fixed-target strong baseline, đủ quyền và khả năng |
| C2s | D0 seed→D2 | So D2 thuần; chi phí seed tính chung |
| C3 | D3 full budget, crop bật/tắt | Strip có lợi độc lập? |
| C3s | D0/D1 seed→D3 | Cold/warm/augment; charge preparation |
| C6 | D6 full budget | In-house continuous full set alternative |
| R4 | matched snapshots + D4 0/1/N blockers | Sửa nông vs deeper, độc lập số admissions |
| R5 | matched snapshots + D5 (MRV/flow optional) | Finite keep/change |
| S0 | same engines, no sharing, static split | Pure portfolio |
| S1 | same engines, sharing, static split | Sharing effect |
| A0 | same engines, no sharing, policy | Allocation effect |
| A1 | same engines, sharing, policy | Interaction (X5) |
Profile S1 here means static sharing, not the registration form Mẫu S1. Best standalone may be final. Reference initial profile D0 → D2 if eligible; not baseline that artificially consumes D2 budget. For D0 fallback in shared pipeline, compare D0 overhead against no seed. Engine set, CPU caps, wall budget, seed schedule must match when claims causal; alternative profiles can compete end-to-end without attribution.

## 5. Invariants
I1 original types/quantity/digest immutable, no test identity shortcuts.
I2 output poses rotation+translation only; original polygon order or circle center. Proxy not source.
I3 wall & pair gap for geometrically feasible states; near/oversize working state explicitly not required.
I4 no certified relation from unknown, approximation or stale scope. Any overlap invalid as feasible.
I5 quota: K(F) meaningful only for feasible F under stated domain; official n exact complete sets after serialization, verify.
I6 only verified serialized output counts toward official best (working overlap can have target counts but not score).
I7 parent owns commit, n monotonic on same input, verify token matches output bytes, no worker output.
I8 archive immutable/delta must match parent; bounded resource; stale self-contained snapshot can be considered with fresh validation.
I9 theorem/finite certificate identity & scope recorded; failure/no solution not global impossible; no implicit carry after edit.
I10 offline, budget end-to-end, trace observable only, no future leakage, no privacy/rights ambiguity promoted to approval.
These clarify R0.4 I1–I10; see 02/03/05 for exact contracts. Feasible region for oversize strip differs from sheet; state carries region tag, not only enum. A verified parent incumbent can anchor later target but may not be best topology; keep diverse equal/smaller k states with bounded archive.

## 6. Coupling map and fallback
D0/D1→D2/D3/D6: warm full/partial only if adapter supports. D3 oversize→translation/crop then D4/D5; D4/D5→D6 new region & pose digest; D6 near-feasible→release neighborhood not claim valid; D2 partial→repair if import can reconstruct original, otherwise standalone. Motifs may dissolve after any step. No exact candidate proof survives shape/policy/region change without scope recheck. Failure of any lane leaves earlier certified bytes. No learned component bypasses supervisor or checker. No mandatory internet/model keys.
