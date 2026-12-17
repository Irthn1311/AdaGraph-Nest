# 06 — Ma trận tương tác và những kiến trúc cạnh tranh cho R0.4

Mục tiêu là một hệ thống thống nhất, nhưng không bắt buộc ghép mọi thuật toán vào một lần chạy. Mỗi sự kết hợp cần có giao diện, tác dụng độc lập và điều kiện kích hoạt. Phân tách kiến trúc chung (bất biến) khỏi cơ chế có thể thay thế, giúp tích hợp trên máy tính của đội mà không khóa hướng nghiên cứu khi chưa có bằng chứng.

## 1. Ma trận 15 cặp trục (tất cả là HYPOTHESIS)

| Cặp | Cơ chế nối | Giá trị mong đợi | Điều kiện thất bại / phép đối chứng |
|---|---|---|---|
| A×B | Contact/NFP + relative motifs/holes | xây dense feasible seeds, tận dụng lặp | seam/boundary loss; same builder contact only, native periodic |
| A×C | Verified conflicts + pocket/angle candidates | graph có quan hệ hình học thật | graph build tốn nhiều hơn search, verify edges; compare on-demand |
| A×D | Gap-aware continuous loss, refinement, cell bounds | mở góc tự do, thoát bế tắc fixed poses | fixed angle + refine và current solver continuous equal time |
| A×E | clearance, angle-cell uncertainty, fit stats | chọn generate/refine/restart theo tín hiệu hình | state rule không có features, same actions |
| A×F | type-level reuse, hull/AABB/SIMD/BVH | giảm chi phí primitive | index maintenance, cache misses, f64 parity, full wall-time |
| B×C | quota-capacity competition, motif feasibility | tránh chiếm vị trí cần cho loại hiếm | capacity proxy không phản ánh pool; compare deficit-only |
| B×D | soft motifs hỗ trợ compaction, archive seeds | tìm thêm bộ ngoài layout lặp cứng | motif khóa search, no motif and periodic-only |
| B×E | chọn order/template/seed bằng state | thích ứng với type distribution | fixed priority, learned chưa generalize |
| B×F | cache relative poses và replicate batched | tái sử dụng chi phí cho các bản sao | cache cost > hit benefit; verify cross-tile |
| C×D | blocker frontier, local graph exact, min-cut quota | giải phóng đúng vật và trả lại, tìm high-value repair | compare direct/resample/continue/exact same pool |
| C×E | flow shortage, candidate conflicts -> decision features | chọn vùng/action tốt hơn | compare scalar deficit/MLP/rule, same pool |
| C×F | graph incremental and sparse, bounded clique build | dùng được graph ở state nhiều mảnh | stale edges, update/degrees cost, rebuild baseline |
| D×E | budget horizon, continuation/restart/LNS selector | cải thiện anytime b | fixed schedule / single engine full time |
| D×F | parallel restart/neighbor, local branch bitset | tăng opportunities per second | CPU budget, overhead, reproducibility; no oversubscription |
| E×F | duration/cost p95, safe masks, compute quota | không chi thời gian vào action quá đắt | overhead predictor, cost miscalibration, anytime baseline |

Không cộng gains từ các cặp. Ví dụ A×F tăng tốc query có thể khiến B/C được cấp nhiều candidates và đổi bottleneck, nên hiệu ứng tổng không tuyến tính. B×C và C×D cùng dùng capacity signal nhưng construction và repair thay đổi distribution state; cần factor test. E phải đánh giá end-to-end sau khi backend/geometry ổn định; đồng thời thiết kế telemetry ngay từ đầu để không mất khả năng làm E.

## 2. Kiến trúc chung (chưa khóa implementation)

```mermaid
flowchart TD
  IN[Input contract and original shapes] --> GEO[Geometry service: proposal, bound, exact query]
  IN --> TARGET[Target and deadline manager: quota k, b, time]
  GEO --> GEN[Candidate generators: contact, pockets, motifs, continuous seeds]
  TARGET --> GEN
  GEN --> STATE[Working layouts + local candidate graph and capacity signal]
  GEO --> STATE
  TARGET --> CTRL[Decision policy and budget]
  STATE --> CTRL
  CTRL --> BUILDER[Construction and from-b growth]
  CTRL --> GLOBAL[Global search: fixed-sheet or strip]
  CTRL --> REPAIR[Local transactions: direct, release, exact, refine]
  GEN --> BUILDER
  STATE --> REPAIR
  BUILDER --> STATE
  GLOBAL --> STATE
  REPAIR --> STATE
  BUILDER --> VERIFY[Independent original-geometry verification and quota trim]
  GLOBAL --> VERIFY
  REPAIR --> VERIFY
  VERIFY -->|valid and improves b| INC[Certified incumbent]
  INC --> TARGET
  INC --> OUT[Deadline-safe JSON]
  STATE --> TRACE[Action and cost telemetry]
  CTRL --> TRACE
  VERIFY --> TRACE
```

Logical view (luồng logic): mũi tên không đòi data đi qua mọi module. Exact query dùng khi kiểm feasibility; validator độc lập là authority nội bộ. Không cho decision module override invariant. Nếu architecture nào không cần graph/learned policy, tắt và đánh giá; API vẫn cung cấp type counts/time/geometry. 
Một module "geometry service" có thể là native library, backend adapter, hoặc interface với nhiều kernels; không service network. Không phân tách thành microservices riêng khi latency/packaging không có lợi, nhưng giữ interface.

### Các giao diện đề xuất cho R0.4, chưa viết code

| Interface | Inputs | Outputs / contract |
|---|---|---|
| OriginalInstance | L,W,g,types,orig vertices/radius,q | immutable typed model + validated IDs |
| Pose / LayoutSnapshot | type_id, (θ,x,y), copy ref optional | state_id, revision, poses, tentative count, status |
| GeometryQuery | instance, poses, tolerance policy | legal / conflict / unknown with evidence, bounds; exact checker separate |
| CandidateGenerator | snapshot, target, type/region, limits | candidates with source, pose, verified/approx flags, cost |
| PatternLibrary | type geometries, quota, limits | motif poses and counts; expansion must verify |
| GraphView | snapshot, pool, version, limits | verified conflicts/blockers, approximate features separate, revision |
| CapacityProbe | fixed F, direct/removal pool, d | optimistic flow count, shortage witnesses, scope; not global infeasible |
| SearchAdapter | instance, k, start state, deadline, seed/threads | result status/poses, verified? (not trusted), trace, provenance, capabilities |
| ActionPolicy | feature view, capabilities, budget | action/params/time cap; no direct output authority |
| IncumbentStore | candidate JSON/poses, verifier result | best certified immutable layout; atomic replace, fallback |
| Telemetry | event/state/action/cost/outcome | trace and reproducibility metadata; separate from submitted JSON |

Hợp đồng có thể chuẩn hóa xuyên engine bằng CommonPose, nhưng warm-start conversion có chi phí. Chỉ gọi "resume" nếu backend giữ internal search state, nếu không là new solver run với bố trí input. Các action trong từng engine có thể không share state trực tiếp; graph repair có thể hoạt động trên independent snapshots.

## 3. Năm tổ hợp cạnh tranh cấp hệ thống

### Hệ X1 — Direct Global / Feasibility-first
A×D×F, engine fixed-sheet hoặc strip continuous; target k, certified incumbent, fallback, restart. Có correct quota wrapping và geometry parity. Đây là strong baseline và có thể là hệ thống cuối nếu các cơ chế khác không thắng; không phải bản demo nhỏ. So D1 builder độc lập, PackingSolver F modes hợp lệ, Sparrow S corrected wall/clearance. Test direct/fixed sheet vs strip; no precomputed answer. 
Ưu điểm: mạnh về tái cấu hình toàn cục, giảm phụ thuộc batch candidate quality. Nhược: có thể khởi tạo nhiều lần, không tận dụng các fit-but-incomplete states/demand-specific signal. Phải profile.

### Hệ X2 — Demand-driven Construction and Pattern
A×B×F, optional C capacity proxy. Tạo layout chủ động theo deficit scarcity, motif pool, residual pocket, border repair/continuous fine placement. Engine global có thể refinement khi tốt. Tận dụng số bản sao lớn, không cần chờ raw b+1 oversize; so với native periodic/mixed blocks và greedy/beam không motif. 
Rủi ro: motif làm cứng layout, pattern preprocessing tốn; không nhầm occupancy với kit. Candidate graph/flow trong phase build là biến thí nghiệm, không mặc định.

### Hệ X3 — Quota-constrained Graph/Local Exact Hybrids
A×C×D×F. Direct-slot, finite pose graph (pairwise vs clique partition), bounded exact oracle/forward-check, release/insert/reinsert. Có thể làm primary solver hữu hạn hoặc local repair module. Mục tiêu hẹp nhưng có hypothesis toán: capacity competition guide chọn loại/vùng và candidate expansion; solution verify continuous original. 
Rủi ro: exact chỉ hữu hạn, pool size quá lớn, flow loose, expensive graph. Compare DB-like candidate strategies/grounded repair and continued engine. Không claim graph được dùng là đóng góp.

### Hệ X4 — Adaptive Portfolio/Search Loop 
A×D×E×F, C/B optional state features. Anytime continuation/restart/target/neighbor/action selection. Đối chứng: best single engine full budget, native selector, static schedule. Cơ chế học optional từ deterministic rules, online stats tới trained ranker/graph RL nếu signal và trace đủ. 
Rủi ro: startup and routing overhead, biased data, policy overfit, local greedy reward; không dùng external runtime models.

### Hệ X5 — Unified AdaGraph-Nest (ứng viên tích hợp cuối, chưa chọn)
Không phải union X1–X4 chạy cùng lúc. Tích hợp bằng **quota-conditioned candidate intelligence**:
- X1 cung cấp base search, X2 cung cấp seeds/build-from-b, X3 cấp feedback về slot competition và reinsertion, X4 chọn chuỗi hành động theo cost.
- Common F/geometry serves every layer, may use engine specialized.
- Khi graph signal không đủ giá trị, degrade về direct builder/global; khi motifs không lợi, remove templates; khi learned không lợi, static/rule policy.
- Tổ hợp có thể thắng nếu cùng tín hiệu quota/capacity làm initial state tốt hơn, repair có khả năng trả lại vật cản tốt hơn, và controller tránh wasted actions. Để kiểm, X5 cần hơn strongest eligible X1/X2/X3/X4 dưới equal compute. Nếu một hệ đơn thắng, chọn nó cho contest và giữ hướng khác thành nghiên cứu tiếp.

## 4. Định hướng prioritization về tri thức, không cắt scope

| Hạng nghiên cứu | Vì sao |
|---|---|
| P0 đúng bài toán: original geometry, quota, safe deadline, robust interface | mọi nhánh phụ thuộc; sửa bug không phải novelty |
| P1 hiểu sâu construction và local-state capacity/reinsertion | điểm yếu pilot, có cơ chế nối hai hướng |
| P1 đối chứng global search và prior art mới (Mosaic, DB-PBBC) | tránh chuyển hướng từ baseline yếu hoặc trùng cơ chế đã có |
| P2 adaptive policy, persistent state features, time cost | liên hệ thực tế với kết quả P0/P1 và đề 120s |
| P2 pattern advanced, exact local/global, geometry acceleration | tiềm năng lớn khi số bản sao/candidate lớn; song song theo interface khi trên PC |
| P3 learned policy/GNN, GPU, parallel graph | giữ trong không gian nghiên cứu; quyết định dựa trên dữ liệu, tài nguyên và effect, không theo dự đoán tốc độ code |

P0–P3 ở bảng này là **mức phân công nghiên cứu**, không phải các đợt pilot P0/P1 cũ, không phải lệnh bỏ nhánh. Không khóa thứ tự tuyệt đối nếu có bằng chứng mới. Tiêu chí để chuyển sang R0.4: từng hệ có input/output/state, invariants, cost driver, baseline, test phân biệt. Khi lựa chọn phương án, ghi "tại sao chưa chọn" cho phương án còn lại; giữ design alternatives thay vì đổi tên tất cả thành AdaGraph-Nest.
