# 09 — Roadmap AdaGraph-Nest

Tư tưởng: tăng trần chất lượng thuật toán trước, đo toàn bộ 1.000 input sau. Không thay mục tiêu cuối vì thời gian thực thi benchmark.

## Đã hoàn thành

- R0.1–R0.7: design survey, contract, phản biện.
- v0.3–v0.5: implementation, native backends, verifier, graph, adaptive policy, bounds/BKS, holdouts phạm vi nhỏ.
- v0.6 progress: quota scan, dual, throughput harness, census; full1000 tạm hoãn.
- A0–A1/v0.6.1: landscape, source audit, factor ablation, cardinal-direct, long horizon, movable warm PoC. Bằng chứng: [report](../experiments/V061/A0-A1/REPORT_VI.md).

## ADA-DO-02 / A2 / v0.6.2

| Lane | Mục tiêu | Trạng thái |
|---|---|---|
| A2.0 | Hotspot audit và native migration matrix | Exact narrowphase chiếm 74–82% ở sáu layout được profile |
| A2.1 | Verification/admission, reserve thích nghi | Parent-only có tín hiệu ở 30 giây. Chưa giảm được timeout tail |
| A2.2 | Mutable warm start, matched cold/warm | Selective và destroy cải thiện trên bốn ca. Full movable một slice có một lỗi cleanup |
| A2.3 | Persistent native/preprocessing | Giữ separator giữa các slice cùng target. Đã đo riêng cache template và mã hóa instance |
| A2.4 | Adaptive orientation và target | Có fixture native cần góc ngoài cardinal. A1 tốt nhất về WA trên panel 24 ca ở 120 giây |
| A2.5 | Escape stagnation / repair | Đạt fixture. Layout thực thử vẫn gặp giới hạn strict seed |
| A2.6 | C++ native verifier/kernel parity và acceleration | Bộ lọc gap C++ qua đối chiếu và chạy shadow. D6 AABB batch nhanh hơn trong microbenchmark |

Native-first nghĩa là chọn hotspot có bằng chứng, không viết lại mọi thứ. Python reference tiếp tục độc lập, native verifier shadow/differential trước production. Không promotion từ microbenchmark đơn lẻ.

[Báo cáo A2](../experiments/V062/A2/REPORT_VI.md) · [Thiết kế A3–A5](../experiments/V062/A2/A3_A5_UPDATED_DESIGN.md)

## ADA-DO-03 · A3–A4 · v0.6.3

- Đưa native hybrid verifier vào admission opt-in với exact fallback và oracle ngoài độc lập. Giảm chi phí fit/wall bằng common-denominator integer arithmetic.
- Kiểm wire→mutable seed ở các bố cục thật. Tách chi phí nhập, quota pool, graph deadline và kết quả `k+1` qua verifier.
- Đo cold, movable warm, persistent, blocker repair và điều phối theo số lần miss. Giữ Cardinal-Direct A1 đóng băng trong các phép so anytime.
- Đưa `team-native` vào panel đối chứng Windows. Lưu các giới hạn portability riêng cho nhánh POSIX.
- Đóng C3 với 256 lượt. Arm tích hợp giảm 32,21% WA trước A1. C4 tái hiện lợi thế của admission trên một P-core ở hai ca chọn từ C3. [Kết quả ghép cặp](../experiments/V063/A3-A4/INTEGRATED_120S_RESULTS.md)

[Báo cáo A3–A4](../experiments/V063/A3-A4/REPORT_VI.md) · [Kế hoạch A5–A6](../experiments/V063/A3-A4/A5_A6_UPDATED_PLAN.md)

## Tiếp theo

- A5: Adaptive Decision Intelligence và reliability. Đo cùng menu với static, theo dõi verified gains và khóa ứng viên sau D3–D4. [Báo cáo A5](../experiments/V064/A5/REPORT_VI.md)
- A6: System composition, qualification, locked holdout và full1000. Xác nhận checker, runtime và quyền dùng backend của BTC.

Astra phản biện độc lập được dự kiến song song, không xem như oracle và không dừng mọi lane chờ phản biện. Không ép mọi thuật toán phải có trong cấu hình cuối.

Mỗi phiên bản mới cần báo cáo, điều kiện thực nghiệm, exact evidence, limitation và maintainer duyệt trước khi cập nhật main. [Thiết kế A2–A6 ban đầu](../experiments/V061/A0-A1/A2_A5_DESIGN.md).
