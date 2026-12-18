# 09 — Roadmap (cập nhật tại v0.6.2)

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

## Tiếp theo

- A3: Geometry and Mathematical Intelligence (cận, vùng trống, symmetry, motif).
- A4: Shared-state Hybrid Search / LNS, graph và continuous repair nếu có lợi.
- A5: Adaptive Decision Intelligence, thu evidence hành động và coverage; so static.
- A6: System composition, qualification, locked holdout và full1000. Xác nhận BTC checker, runtime và backend eligibility.

Astra phản biện độc lập được dự kiến song song, không xem như oracle và không dừng mọi lane chờ phản biện. Không ép mọi thuật toán phải có trong cấu hình cuối.

Mỗi phiên bản mới cần báo cáo, điều kiện thực nghiệm, exact evidence, limitation và maintainer duyệt trước khi cập nhật main. [Thiết kế A2–A6 ban đầu](../experiments/V061/A0-A1/A2_A5_DESIGN.md).
