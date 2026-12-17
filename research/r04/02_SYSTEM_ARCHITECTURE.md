# Kiến trúc toàn hệ thống

## 1. Bài toán và design envelope
Đặt chi tiết cứng trong tấm 6000×1500 mm với khe giữa chi tiết g=1 mm, chạm tường được phép; đa giác (đơn giản, CCW, giữ thứ tự đỉnh, 3–256) hoặc hình tròn; xoay và tịnh tiến, không scale/reflection. Input có số lượng q_i của từng loại trong bộ; tối đa 30 loại, tổng q_i ≤40. Output chỉ chứa các bộ hoàn chỉnh. Giới hạn 120 giây/test. Tối đa hóa n; WA = LW − n Σq_i a_i. Xem tệp 03 cho semantics và tolerance.

Tách **kiến trúc** khỏi **thuật toán chạy**: X5 là tập hợp các interface cho phép nhiều lựa chọn, không ấn định rằng graph, exact solver, learned policy và mọi pattern là bắt buộc. Một profile đơn giản vẫn có thể thắng profile phức tạp. Mỗi profile có fallback, thời gian và report riêng.

## 2. Kiến trúc logic
```mermaid
flowchart TD
 I[Official JSON] --> N[Canonical input and shape store]
 N --> K[Geometry and independent checker]
 N --> M[Target and state manager]
 K --> G[Candidate and spatial service]
 G --> P[Pattern and motif store]
 G --> C[Conflict and quota service]
 M --> O[Portfolio controller]
 P --> E[Search engine adapters]
 C --> E
 G --> E
 O --> E
 E --> M
 M --> V[Independent certification]
 N --> V
 V --> B[Verified incumbent archive]
 B --> O
 B --> Y[Single official output]
 R[Deadline and resource supervisor] --> O
 R --> Y
```
Tránh phụ thuộc vòng ở cấp code: controller gọi interface engine, engine chỉ nhận context snapshot + services, trả proposal/event; state manager áp dụng, validator trả chứng nhận; policy đọc telemetry, không được gọi trực tiếp checker để chỉnh quyết định hợp lệ.

### L0 — Official I/O, supervisor, verifier
Parse một lần, validate schema và invariants; identity canonical digest. Supervisor sở hữu deadline, stdout protocol, fallback, child lifecycle. Verifier độc lập với engine, không dùng raster/proxy để quyết định output; nhận serialized candidate output, reconstruct từ nguyên bản, kiểm tất cả cặp và quota. Có thể dùng kernel robust độc lập/second validator trong dev; không được giả định tương đương khi chưa test.

### L1 — Geometry và candidate service (A, F)
Immutable shape store, polygon/circle analytic, area, radius bound, orientation. Spatial index / broad phase (lọc thô) bảo thủ; narrow phase (kiểm chi tiết) đúng theo geometry policy. Candidate generator tạo contact/biên, cặp motif, NFP (đa giác không vừa), grid/adaptive angle, sampling, engine poses; mỗi candidate có nguồn, revision, loại, giá trị proxy, trạng thái kiểm. Các cache static (shape-pair/relative angle/gap) khác dynamic (layout revision). Engine có thể bypass candidate generation để tối ưu continuous, nhưng output luôn qua L0.

### L2 — Pattern, graph, quota (B,C)
- Pattern bank: relative poses một nhóm shape, footprint được kiểm; inventory vector; placement transforms; có thể tháo và sửa, không biến pattern thành rigid bắt buộc.
- Shape graph: quan hệ static hỗ trợ chọn cặp/motif; cạnh không phải chứng nhận feasible toàn layout.
- Blocker map: pose -> tập instance đang giữ, refresh sau thay đổi.
- Conflict graph: pose vs pose với chứng cứ cặp không thể đồng tồn tại; clique/fractional/quota-capacity; lazy/partial graph phân biệt known conflict, verified compatible, unknown.
- Quota service: deficits, released inventory, finite-pool capacity relaxation (thư giãn), matching/cut features. Không dùng kết quả infeasible scope-local để bác bỏ toàn bộ instance.

### L3 — Search adapters (D)
| Adapter | Chức năng | Vai trò |
|---|---|---|
| D0 Construct | Greedy/portfolio contact từ P0, dễ giải thích | Nguồn incumbent nhanh; standalone |
| D1 Motif/periodic | Ghép/cắt motif theo inventory, contact refinements | Tạo mật độ, warm-start |
| D2 Global direct | Fixed-bin / knapsack/continuous, compatible external hoặc internal | Đối chứng mạnh; engine chính ứng viên |
| D3 Strip/refinement | Strip packing và nén/định hình lại diện tích | Warm start; chỉ nhận nghiệm khi fixed sheet kiểm được |
| D4 Local repair | Direct, 1–N blocker release, ejection, joint reinsertion | Cross-engine repair |
| D5 Finite exact/pool | MILP/CP-SAT/custom branch-and-bound trên candidate pool theo quota/conflict | Đối chứng finite; exact chỉ trong phạm vi pool |
| D6 Hybrid | Ghép adaptive cells, pool exact, continuous polishing | Cơ chế cải tiến, giữ nguyên các bước có thể tách |

Các tên trên là hợp đồng kiến trúc; không phải tuyên bố đã cài. Candidate engine external phải có adapter semantics (shape, gap, pose, multiplicity, seed, stop, license). Nếu chỉ trả bitmap hoặc normalize mất rigid coordinates thì không thể làm incumbent trừ khi chuyển về gốc và kiểm độc lập.

### L4 — State manager và target manager
Quản lý bố cục working (có thể partial/overlap có gắn nhãn), verified incumbent và archive theo n, trạng thái challenge k, counts, topology, revision; không publish working state. Cung cấp immutable snapshots và hợp đồng transaction. Target manager phân biệt current verified k* với target k, available bound; không coi thất bại heuristic là infeasible. Cho phép jump k, trim oversized solution, repair nhiều nguồn.

### L5 — Decision & HPC (E,F)
- Controller (rule/statistical/learned optional): chọn target, lane, operator, thời lượng, pool config, accept/restart; action mask theo validity/capability/resources.
- Supervisor: time budget, memory, CPU token, subprocess; không trao quyền safety cho policy.
- Telemetry: elapsed (monotonic wall-clock), action, result, reason code, candidate density, deficits, cache, verified progress, trace. Offline learning có thể học chọn operator hoặc dự báo gain; runtime self-learning không bắt buộc; không mô tả policy này là LLM hoặc AI tự học nếu chỉ rule.

## 3. Biên process
```mermaid
flowchart LR
 J[Judge invocation] --> S[Parent supervisor]
 S --> B[Immutable bytes of verified best]
 S --> W[Search worker / engine]
 W --> S
 S --> V[Certifier]
 V --> B
 B --> X[Final serialization / output]
```
Modular monolith trước; external native backend có thể subprocess. Không microservice/network runtime. Parent có thể certify đồng bộ hoặc certifier worker có bound, nhưng không publish bytes trước khi nhận token. Parent chỉ ghi official stdout một lần; diagnostic dev -> stderr/file nếu protocol cho phép. Worker chết/hết deadline không làm mất incumbent đã xác nhận. Đây là thiết kế giảm rủi ro, không bảo đảm đạt limit khi protocol/hardware chưa xác minh.

## 4. Chạy riêng và phối hợp
- Profile DIRECT: D2, chứng nhận; optional trim.
- Profile PATTERN: D0/D1, exact contact/refine.
- Profile REPAIR: constructor hoặc fixed snapshot, D4/D5, graph quota.
- Profile PORTFOLIO: dùng nhiều engine độc lập, quyết định chia tài nguyên.
- Profile INTEGRATED: truyền verified snapshot/seed, sử dụng D4/D5 cho bottleneck, D3 refine, policy điều phối; mọi module có feature flag.
- Profile REFERENCE: oracle mạnh hơn/long budget chỉ offline; không so trực tiếp để tuyên bố tốc độ judge.

Nếu đối chứng trực tiếp thắng integrated, dùng direct là default. Nếu integrated thắng chỉ vài nhóm workload, route có điều kiện và đo holdout. Nếu một công nghệ chỉ mang lại insight hoặc fallback, vẫn giữ trong blueprint nhưng không cần bật mặc định.

## 5. Điểm độc lập kiểm chứng
Mỗi engine phải chạy standalone bằng common input, nhận budget công bằng, xuất exact canonical placement. Mọi lane có tự do representation nội bộ; adapter chịu trách nhiệm đổi tọa độ. Không yêu cầu mọi engine cập nhật shared state trực tiếp, tránh race và invalid graph. Chỉ share immutable snapshot, motif đã kiểm, cache static có key đầy đủ; không share một candidate pool động mà thiếu revision. Các engine/worker không giả định thứ tự ID của test hoặc stored solution.
