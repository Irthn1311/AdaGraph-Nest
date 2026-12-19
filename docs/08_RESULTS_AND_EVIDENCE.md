# 08 — Kết quả và bằng chứng

Mốc A2 / v0.6.2 khóa ở `83769b0`. Báo cáo A3–A4 giữ riêng các phép so development theo pha và lớp CPU. [Báo cáo A2](../experiments/V062/A2/REPORT_VI.md) · [Báo cáo A3–A4](../experiments/V063/A3-A4/REPORT_VI.md)

| Mốc | Bằng chứng chính | Tài liệu |
|---|---|---|
| P0–R0.7 | Khảo sát, pilot, phản biện và contract | [Index](../research/INDEX.md) |
| v0.3 | Tích hợp engine/harness ban đầu | [Evidence](../research/system-v03/EVIDENCE.md) |
| v0.4 | D6-ILS warm, E0–E4, 60 holdout hợp lệ (30/60/120s) | [Report](../research/system-v04/REPORT_VI.md) |
| v0.5 | Certified bounds, BKS và native quota ladder | [Report](../research/system-v05/REPORT_VI.md) |
| v0.6 | Native/dual/parallel checkpoint; chưa hoàn tất full1000 | [Progress](../research/system-v06-progress/README_VI.md) |
| v0.6.1 | Native audit, factorial, Cardinal-Direct, warm-start PoC | [Report](../experiments/V061/A0-A1/REPORT_VI.md) |
| v0.6.2 | A2 native verifier, warm persistence, 24 ca ghép cặp ở 120 giây | [Report](../experiments/V062/A2/REPORT_VI.md) |
| v0.6.3 | A3–A4 native admission, fit/wall, warm, repair và team-native | [Report](../experiments/V063/A3-A4/REPORT_VI.md) |

## A0–A1 · Đối chứng đã khóa

| Recipe (12 development) | Bộ @120s | WA m² @120s | Bộ @300s | WA m² @300s |
|---|---:|---:|---:|---:|
| Quota ladder v0.5 | 217 | 34.174606 | 242 | 28.028157 |
| Bound + orthogonal v0.6 | 214 | 35.366982 | 231 | 31.294109 |
| Cardinal-direct | 246 | 24.672231 | 254 | 22.263272 |

120s: challenger thắng/hòa/thua 10/2/0 so v0.6, 9/3/0 so v0.5. Giảm WA 30,24% và 27,81% tương ứng. 300s nghiên cứu, không phải budget thi. 276/276 benchmark mới qua verifier tham chiếu (bao gồm valid empty), 549 passed / 25 skipped theo report Windows.

44 ca registry: 32 phân tầng, 12 diagnostic. Vòng dài 12 ca development, một seed, đã dùng chọn challenger; ladder chạy đợt riêng cùng mask nhưng tải khác. Không claim speedup timing rộng hoặc tổng quát trên 1.000.

## Nút thắt

- Historical worker verifier timeout 124/244; hai lần verifier trung vị tổng 4,546 s trên 120 action có đầy đủ receipt.
- 6 layout hậu kiểm hợp lệ tương ứng 12 action timeout; không đổi điểm lịch sử, không suy rộng mọi timeout.
- Warm start C++ có fixture và hai layout development đạt quota mới, một replay thiếu hai pose ở initialization; chưa đo lợi ích cold/warm matched.
- Median gap BKS tới upper bound 4,5 bộ trên 12 ca dài, 0/12 đạt chứng minh tối ưu trong R0.7.
- Census 1.000 input có tổng upper bound 22.148 bộ, không phải thành tích hay optimum tổng thực tế.
- Full1000 v0.6 tạm dừng ở 160/4.000 lượt 120s, 1.054/6.000 lượt 15s; không kết luận score toàn bộ.

Nguồn: [ledger và scope](../experiments/V061/A0-A1/EXPERIMENT_LEDGER/README.md), [120s](../experiments/V061/A0-A1/EXPERIMENT_LEDGER/horizon120.json), [300s](../experiments/V061/A0-A1/EXPERIMENT_LEDGER/horizon300.json), [bottleneck](../experiments/V061/A0-A1/BOTTLENECK_DECOMPOSITION.md), [landscape](../experiments/V061/A0-A1/PERFORMANCE_LANDSCAPE.md).

Các kết quả ở mục A0–A1 được trích từ ledger đã đóng của giai đoạn đó. Các bảng v0.6.2 và v0.6.3 nằm trong từng báo cáo campaign.
