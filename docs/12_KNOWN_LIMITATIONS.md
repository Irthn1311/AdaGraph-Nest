# 12 — Giới hạn và vấn đề mở

Tính đến checkpoint hoàn chỉnh A0–A1/v0.6.1:

| Vấn đề | Trạng thái / hành động |
|---|---|
| Official checker | Chưa xác minh authoritative grader; demo 13/16 synthetic đồng thuận với reference ở v0.6 |
| Backend eligibility | MIT hoặc open source không tự đồng nghĩa được BTC cho dùng; xác minh quy định, dependency và disclosure |
| Resource rules | 120s local judge-like, giới hạn resource chính thức cần xác nhận |
| Full dataset | 1.000 census hoàn tất nhưng benchmark full1000 chưa hoàn tất, đang hoãn |
| Selection bias | 12 development đã dùng chọn challenger; một seed; 30s/120s không tổng quát mặc định |
| Timing | Ladder v0.5 khác đợt, khớp mask nhưng tải khác; không claim controlled speedup giữa đợt |
| Bounds | U là cận theo mô hình, BKS là incumbent quan sát; nhiều ca chưa biết optimum |
| Warm start | Correctness PoC trên fixture và hai layout; chưa chứng minh benefit matched; import có thể mất pose |
| Verifier | Overhead/timeout và kiểm định lặp được đo; accelerated C++ chưa có chứng cứ production |
| Graph | Dựng graph và finite search còn đắt; kết quả âm chỉ có phạm vi candidate pool |
| Decision Model | Coverage/fallback hạn chế; lợi ích learned policy chưa được chứng minh |
| Native persistence | Chưa xác nhận continuation/cache giữa target, lifetime và memory phải được guard |
| Cross-platform | Windows là host tham chiếu; không tuyên bố Linux / judge parity chỉ từ syntax/test |
| Raw data | Private manifest, layout, binaries, external data không đủ trong public clone |
| Version naming | Python package metadata có thể là 0.6.0 trong khi research checkpoint là v0.6.1; dùng commit/recipe để định danh |
| A2 | Đang triển khai; native-first chỉ là định hướng, không phải kết quả đã đo |

## Fail-closed principles

Không bỏ verifier để đạt timing, không xuất proposal sau deadline, không dùng BKS lookup, không xóa các lượt thất bại. Không chứng minh global infeasible từ discrete angle, finite pool, timeout hoặc heuristic miss. Không coi hết 120s có valid empty là algorithm quality tốt.

Xem [báo cáo A0–A1](../experiments/V061/A0-A1/REPORT_VI.md) và [progress v0.6](../research/system-v06-progress/README_VI.md). Cập nhật bảng khi có evidence mới, không suy diễn kết quả của chiến dịch đang chạy.
