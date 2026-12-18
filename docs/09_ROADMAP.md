# 09 — Roadmap (cập nhật tại v0.6.1 / 18-12-2026)

Tư tưởng: tăng trần chất lượng thuật toán trước, đo toàn bộ 1.000 input sau. Không thay mục tiêu cuối vì thời gian thực thi benchmark.

## Đã hoàn thành

- R0.1–R0.7: design survey, contract, phản biện.
- v0.3–v0.5: implementation, native backends, verifier, graph, adaptive policy, bounds/BKS, holdouts phạm vi nhỏ.
- v0.6 progress: quota scan, dual, throughput harness, census; full1000 tạm hoãn.
- A0–A1/v0.6.1: landscape, source audit, factor ablation, cardinal-direct, long horizon, movable warm PoC. Bằng chứng: [report](../experiments/V061/A0-A1/REPORT_VI.md).

## Đang làm: ADA-DO-02 / A2 / v0.6.2

| Lane | Mục tiêu | Trạng thái |
|---|---|---|
| A2.0 | Hotspot audit và native migration matrix | Đang triển khai, chưa có báo cáo mới |
| A2.1 | Verification/admission, reserve thích nghi | Kế hoạch thực nghiệm |
| A2.2 | Mutable warm start, matched cold/warm | PoC A1; performance còn mở |
| A2.3 | Persistent native/preprocessing | Nghiên cứu khả thi |
| A2.4 | Adaptive orientation và target | Nghiên cứu |
| A2.5 | Escape stagnation / repair | Nghiên cứu |
| A2.6 | C++ native verifier/kernel parity và acceleration | Định hướng mới, chưa xác nhận |

Native-first nghĩa là chọn hotspot có bằng chứng, không viết lại mọi thứ. Python reference tiếp tục độc lập, native verifier shadow/differential trước production. Không promotion từ microbenchmark đơn lẻ.

## Tiếp theo

- A3: Geometry and Mathematical Intelligence (cận, vùng trống, symmetry, motif).
- A4: Shared-state Hybrid Search / LNS, graph và continuous repair nếu có lợi.
- A5: Adaptive Decision Intelligence, thu evidence hành động và coverage; so static.
- A6: System composition, qualification, locked holdout và full1000. Xác nhận BTC checker, runtime và backend eligibility.

Astra phản biện độc lập được dự kiến song song, không xem như oracle và không dừng mọi lane chờ phản biện. Không ép mọi thuật toán phải có trong cấu hình cuối.

Mỗi phiên bản mới cần báo cáo, điều kiện thực nghiệm, exact evidence, limitation và maintainer duyệt trước khi cập nhật main. [Thiết kế A2–A6 ban đầu](../experiments/V061/A0-A1/A2_A5_DESIGN.md).
