# AdaGraph-Nest | Research Foundation v0.2

> **Start here for the latest research:** [R0.2 — Deep Literature Review & Specification Audit](r02/00_R02_READ_FIRST.md). The original R0.1 files below remain historical; R0.2 supersedes any conflicting assumptions, adds PackingSolver as a strong comparator, and refines the complete-kit objective. No solver changes or new experiments.
**Ngày:** 17/12/2026 (Asia/Saigon) · **Trạng thái:** thiết kế để phản biện, chưa triển khai solver mới.

## Quyết định
Dừng mở rộng prototype P0/P1. Dùng chúng như bằng chứng thăm dò, không chọn Graph Repair làm trung tâm chỉ vì một case đẹp. Nghiên cứu một hệ thống thống nhất: **Set-Aware Adaptive Graph-Guided Search for Irregular 2D Nesting**. Mục tiêu thật là bộ hợp lệ tối đa trong giới hạn thời gian, không phải số module AI.

## Bản đồ hồ sơ
| File | Nội dung và cách đọc |
|---|---|
| [01_PROBLEM_FORMULATION.md](01_PROBLEM_FORMULATION.md) | Mô hình toán, luật, điều kiện khả thi, cận |
| [02_LITERATURE_SURVEY.md](02_LITERATURE_SURVEY.md) | 10 trục, catalog nguồn và giới hạn khảo sát |
| [03_COMPETING_ARCHITECTURES.md](03_COMPETING_ARCHITECTURES.md) | So sánh họ thuật toán, baseline cạnh tranh |
| [04_DATA_AND_EVIDENCE.md](04_DATA_AND_EVIDENCE.md) | Đặc trưng dữ liệu, kết quả lịch sử, sai lệch |
| [05_RESEARCH_GAPS.md](05_RESEARCH_GAPS.md) | Vùng trùng lặp, khoảng trống có thể kiểm chứng |
| [06_HYPOTHESES.md](06_HYPOTHESES.md) | Giả thuyết, đối chứng, tiêu chí bác bỏ |
| [07_UNIFIED_ALGORITHM.md](07_UNIFIED_ALGORITHM.md) | Kiến trúc thuật toán multi-scale, mục tiêu và controller |
| [08_SYSTEM_DESIGN.md](08_SYSTEM_DESIGN.md) | Contract, geometry, deadline, validator và trace |
| [09_EVALUATION_PROTOCOL.md](09_EVALUATION_PROTOCOL.md) | Kiểm chứng đúng/sai, benchmark thực, thống kê |
| [10_ROADMAP_AND_RISK.md](10_ROADMAP_AND_RISK.md) | Chiến lược thi, công việc và rủi ro |
| [11_HANDOFF_CODEX.md](11_HANDOFF_CODEX.md) | Bàn giao khi chuyển sang máy người dùng |

## Kết luận nghiên cứu cấp cao
1. Global overlap elimination (khử chồng lấn toàn cục) là một baseline rất mạnh, không chỉ tham lam xếp từng mảnh.
2. Set multiplicities (bội số theo bộ) cho phép tái sử dụng quan hệ hình học và đặt mục tiêu n+1; không đồng nghĩa ép mỗi bộ nằm cạnh nhau.
3. Đã có periodic nesting, pair clustering, graph compatibility, failure-aware graph LNS và geometry-aware RL. Không tuyên bố mới chỉ vì kết hợp graph/AI/nesting.
4. Đề xuất ba cơ chế bổ sung và có thể tắt riêng: soft motif, explicit deficit repair, time-aware routing. Global solver vẫn là đối chứng và đường thoát khỏi bẫy cục bộ.
5. Kiểm chứng trên máy thật với official validator nếu có, giữ nguyên baseline, đồng ngân sách end-to-end và dữ liệu chưa tune. CI chỉ hỗ trợ reproducibility, không chứng minh giá trị thi.
6. Mọi tỉ lệ cải thiện đã báo cáo là historical pilot, không phải thành tích chính thức. Chưa có benchmark mới trong giai đoạn này ngoài mô tả đặc trưng 12 file cũ.

## Quy ước bằng chứng
- **V**: xác minh trực tiếp nguồn (README BTC hoặc giấy tờ được đọc).
- **P**: kết quả pilot cũ được đọc lại; không tái chạy trong vòng này.
- **L**: nhận định từ tài liệu, phạm vi đọc ở 02.
- **H**: giả thuyết/thiết kế mới; chưa có chứng cứ.
- **O**: luật/điều kiện còn mở, cần BTC xác nhận.
Không biến H/O thành V. Không đánh đồng một trạng thái có thấp overlap với nghiệm hợp lệ.
