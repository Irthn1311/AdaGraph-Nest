# AdaGraph-Nest — Báo cáo P1 (17/12/2026)

## 1. Mục tiêu
Chuyển từ MaxRects P0 sang nền tảng hình học mạnh Sparrow/Jagua, kiểm tra tín hiệu của chiến lược khai thác layout gần khả thi và sửa thiếu hụt theo bộ. Dữ liệu: 12 instance train đã dùng ở P0, chưa phải tập kiểm thử độc lập.

## 2. Kết quả thực nghiệm
| Phương án | Tổng bộ | Tổng diện tích vải thừa (m²) |
|---|---:|---:|
| P0 Greedy | 184 | 39.651071 |
| P0 Portfolio | 193 | 35.920145 |
| B1 — Sparrow + incumbent P0 | 208 | 30.369737 |
| B1 + window harvesting | 208 | 30.369737 |
| B1 + window + graph repair | 209 | 29.851061 |
| B1 + thêm một lần chạy Sparrow | 209 | 30.089326 |

Mọi incumbent B1 và graph ở 12 instance được kiểm tra lại bằng GEOS validator độc lập, cùng các output cải thiện của control. 18/18 unit tests pass. 9/12 trường hợp B1 cải thiện P0, 3 tie; Graph cải thiện 1/12 so với B1, 11 tie; Graph vs extra Sparrow: 1 win, 10 tie, 1 loss. WA giảm khoảng 16.90% so P0 Portfolio và 1.71% so với B1. WA thấp hơn extra Sparrow 0.79% trong pilot này, nhưng thời gian bổ sung không khớp tuyệt đối, không đủ cơ sở tuyên bố ưu thế. B1 dùng 12s danh nghĩa, trung vị thời gian bổ sung 9.95s, chưa tính tạo P0. Graph có 4s search sau window extraction (trung vị toàn bộ bổ sung 4.26s); control thêm Sparrow có 4s subprocess timeout, 3s inner solver, trung vị 3.80s và 5 timeout. Thời gian phụ thuộc môi trường, chưa đo cùng 120s end-to-end. 
Chi tiết từng instance trong p1_metrics.csv; raw proposals, valid candidates, diagnostic logs trong ZIP. Không được nộp raw oversize.

## 3. Phân tích cơ chế
set_000017: B1 12 bộ. Một proposal 13 bộ dài ~6049.87 mm. Trích cửa sổ trong 6000 mm giữ 372 mảnh/377, thiếu 5 mảnh. Sửa cục bộ thành công: 3 insert trực tiếp, sau đó một nhóm hai pose tương thích, gỡ/reinsert blocker, đủ 377 mảnh. WA 2.775881 -> 2.257204 m²; giảm 0.518677 m² (~18.69%). Graph search ~0.51s, toàn bộ hậu xử lý ~0.76s. Trong ablation độc lập cùng window, seed 555 và cap 2s:
- Direct-only: còn 2 mảnh thiếu.
- Single-deficit repair: đủ 13 bộ (~0.54s).
- Joint-deficit repair: đủ 13 bộ (~0.59s).
Extra Sparrow seed 559 timeout trên case này; lưu ý probe ban đầu với Sparrow seed 555 chạy 3s đã đạt 13 bộ, width ~5997.49 mm, nên không thể nói Sparrow không giải được.
set_000002: extra Sparrow nâng 24 -> 25 bộ, graph không nâng; đây là lý do cần lựa chọn operator theo trạng thái thay vì áp đặt graph ở mọi instance.
Harvest-only không tạo thêm bộ ở pilot này nhưng cung cấp trạng thái thiếu hụt gần khả thi có thể sửa.

## 4. Kiến trúc nghiên cứu tiếp theo
AdaGraph-Nest vẫn là một solver, không phải nhiều mô hình ML ghép lại.
- Geometry kernel: Sparrow/Jagua cho global search, GEOS validator cho output, geometry cache cho repair.
- State: incumbent n bộ, target n+1, số lượng thiếu theo type, diện tích thiếu/A_set, số/blocker area, excess width, elapsed/time remaining, lịch sử cải thiện.
- Operator pool: tiếp tục Sparrow/restart; harvest; direct insert; single ejection/reinsert; joint ejection/reinsert; compaction (chưa thực hiện).
- Decision layer đề xuất: rule-based trước (có thể kiểm thử ngưỡng thiếu hụt nhỏ, không mặc định ngưỡng 5 hay 8 đã đúng), sau đó contextual bandit học xác suất lợi ích theo feature và compute. Reward ưu tiên hoàn thành bộ hợp lệ; ghi nhận thời gian, WA, dùng intermediate deficit/overlap như tín hiệu phụ. Không tự thay model weights trong P1. 
- Joint graph giữ dạng optional; chỉ bật sau single stalls và khi candidate graph cho neighborhood tốt. Cần chứng minh ablation có lợi.
- GNN/RL là extension sau khi dữ liệu operator outcome đủ lớn; chưa có bằng chứng cần thiết.

## 5. P2 proposed execution gates
G0: xác minh official checker/format/rules về thư viện có sẵn và CPU. 
G1: freeze 50–100 train instance khác (chia tầng theo số type, mảnh/bộ, concavity nếu có), không dùng để tune; tách subset discovery. 
G2: chạy B1 strong ở 30/60/115s, cùng 1 worker, seed schedule, watchdog bao gồm toàn bộ pipeline (parse, P0, search, validation, export). So sánh thêm Sparrow vs direct+single vs joint với cùng deadline. 
G3: collect operator traces; experiment rule router, test ablation & budget; only learn bandit if it improves held-out effectiveness.
G4: optimize candidate geometry/caches or native backend if time bottleneck proven; test circles, thin pieces, near clearance/boundary. Keep previous valid output atomically. No official performance or eligibility claim before verification.

## 6. Hạn chế
Không phải nghiệm tối ưu toàn cục; failure/timeout không phải infeasible certificate. Không có official checker parity, luật cho phép mã ngoài chưa xác nhận, sample reused train only, một seed schedule. Graph uses sampled orientations and poses, not all continuous angle solutions; fixed-spacing conservative margins. Graph handles polygons only; circle path uses conservative shape approximation in Sparrow and exact radius in validator. Time cap graph cooperative, not yet 120s hard deadline. Không có GNN/RL/adaptive controller thật. Tất cả kết quả là research pilot.
