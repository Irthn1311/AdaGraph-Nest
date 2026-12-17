# Kiến trúc cạnh tranh, tích hợp và tương tác

## 1. Giữ năm hướng R0.3 dưới cùng một môi trường
| Hướng | Điểm mạnh cơ chế | Rủi ro chính | Vai trò ở R0.4 |
|---|---|---|---|
| X1 Global/direct fixed-bin | Toàn cục, optimize trực tiếp mục tiêu/feasibility khi solver đúng quota | Chi phí tìm kiếm continuous, targeting quãng k, backend semantics | Đối chứng/chính, nguồn nghiệm cho graph |
| X2 Demand-driven construction/pattern | Tạo nghiệm nhanh, sử dụng hình học và inventory, tận dụng motif | Pattern lock-in, rìa sheet, kẹt một loại, phụ thuộc order | Builder và warm-start; standalone |
| X3 Quota graph/local exact | Cấu trúc hóa bottleneck, ejection/joint, finite certificate | Pool thiếu, graph cost, locality và false pruning | Repair/finite exact, có thể chạy từ mọi engine |
| X4 Adaptive portfolio | Chọn engine theo instance/state/resource, không cần một solver thắng mọi nơi | Router overhead, selection bias, no benefit if one dominates | Controller, profile độc lập so static |
| X5 Integrated envelope | Cho các module dùng chung contract/chứng nhận, giao snapshot | Complexity, không đảm bảo synergy, integration mismatch | Kiến trúc hệ thống; không phải engine phải thắng |

Không chấm điểm giả tạo chưa có evidence. Kết luận ưu thế là empirical question. Chọn thành phần theo value/validity; novelty không làm gate.

## 2. Các đường tích hợp nên khảo sát
- T1 Direct-only: strong comparator trả nghiệm, verifier; chỉ thêm trim nếu cần đúng quota.
- T2 Builder → repair: kiểm motif/contact state có giúp repairing tốt; matched snapshot.
- T3 Direct → repair: thử trên incumbents mạnh hơn P0, đánh giá graph có còn cải thiện hoặc chỉ sửa lỗi builder yếu.
- T4 Pattern → global/direct warm start: chỉ nếu adapter hỗ trợ; so against same direct with same initialization budget.
- T5 Finite → continuous refine: exact discrete quota solution có thể mở đường cho layout continuous; no overclaim.
- T6 Parallel independent engines: max of results trong total budget, không cross-state.
- T7 Controlled share: archive layout/motif, choose repair based on deficit, cost-aware routing; so T6.
- T8 Selective integration: use only module when feature predicts benefit; so strongest T1/T2/etc across family.

T1 không phải đối thủ "cần đánh bại để chứng minh graph tồn tại"; nó có thể là core. Nếu T3 thất bại, vẫn hỏi X3 có giá trị trong family khác, cost reduction, certification finite branch hoặc as reference; chỉ hold product path khi evidence không đủ. Nếu X2 tạo nhanh nhưng kém về n, dùng làm initial incumbent nếu overhead không làm direct giảm gain. Nếu T4 warm-start làm solver kẹt, retain independent lane.

## 3. Ma trận tương tác có ý nghĩa
Kế thừa 15 cặp trục R0.3; mỗi cặp có nơi gặp và failure mode:
| Cặp | Tương tác | Kiểm chứng |
|---|---|---|
| A-B | geometry xác nhận motif | pattern transformed đúng, boundary loss |
| A-C | exact conflict/candidate graph | false edges/nonedges, tolerances |
| A-D | exact vs proxy trong engine | precision, runtime, global acceptance |
| A-E | cost/shape features | policy không khai validity |
| A-F | batched geometry/cache | exact parity, throughput |
| B-C | motif inventory/blocker | break motifs, clique thật |
| B-D | construction warm-start/global | end-to-end matched cost |
| B-E | choose motifs theo quota | heldout gain, selection |
| B-F | reuse local motif geometry | cache key/eviction |
| C-D | graph/flow + finite/exact | pool fixed vs expanded, add errors |
| C-E | cut/deficit signals for routing | feature ablation vs raw counts |
| C-F | lazy edge / incremental index | revision correctness, memory |
| D-E | engine allocation/stop | best fixed vs adaptive |
| D-F | threads/native kernels | cores/time matched |
| E-F | scheduling + cost model | resources/deadline, policy overhead |

Tránh gán synergy chỉ vì cùng xuất hiện trong architecture. Thử effect riêng và interaction tại đúng unit. Ví dụ G (graph) vs extra Sparrow P1 có cùng tổng 209 kit trên 12 cũ nhưng WA khác nhẹ; không đủ xác định graph effect do unequal time/017 và confounds. So sánh single vs joint cũng không tách số blockers release. Coi đó là gợi ý cách test, không phải lý do dừng.

## 4. Giả thuyết cơ chế có thể bác bỏ riêng
H1 Geometry multi-stage giảm chi phí mà không mất feasible pose bởi unsound pruning; comparator exact/simple broad-phase.
H2 Motif có lợi cho construction hoặc warm-start tại family có shape complementarity và inventory phù hợp; comparator no-motif cùng thời gian.
H3 Quota relaxation phát hiện branch thiếu sức chứa hơn raw count, làm repair giảm waste; comparator raw count, simple per-type capacity, full finite comparator.
H4 Joint/ejection neighborhood giúp rescue tại loại blocker coupling mà direct/single không xử lý được; comparator same F/k/candidate budget, random/greedy/ejection variants.
H5 Continuous/strong direct engine + local finite repair có synergy, không chỉ extra time; comparator direct extension vs repair same elapsed/resources.
H6 Policy route có benefit qua shape/state heterogeneity; comparator best fixed, static portfolio, oracle only offline.
H7 HPC acceleration nâng số query/action có ích trong cùng time, không chỉ microbenchmark, validity parity.
H8 Cross-engine sharing hữu ích hơn portfolio independent, not negative transfer; comparator matched total resources, same engine set.
H9 Certified upper bound giúp dừng sớm khi tight hoặc tránh target impossible, không loại nghiệm tốt; comparator area/simple bound.
Tất cả là giả thuyết PROBE_NOT_RUN cho R0.4 (chi tiết ledger), không claim original. Một giả thuyết không thắng không phủ định nhóm trục.

## 5. Nguyên tắc giữ/thay/bác bỏ
- Nếu mạnh hơn trên official endpoint và valid/fair, ưu tiên tích hợp; nếu cost/complexity cao, cần profile-selective, không loại vì prior art.
- Nếu microbenchmark nhanh mà end-to-end không tăng n/không giảm official elapsed, hold claim về value, có thể giữ tối ưu nền an toàn.
- Nếu exact certificate sai do implementation, fix and replay; nếu proof mathematically sai, reject proof trong scope và redesign.
- Nếu failed pool-local, mở pool/release/rotation; nếu stable negative over relevant states with strong controls, trạng thái hypothesis REJECT_SPECIFIC hoặc PRODUCT_DISABLED.
- Nếu comparator dominates all realistic test groups matched, adopt it and reconsider investment; không dùng kết quả cũ yếu để cứu.
- Nếu evidence conflict/hardware khác, label HOLD/REOPEN.
- Định kỳ đọc lại R0.1/2/3, kể cả components inactive. Không mang tất cả vào runtime tự động.
