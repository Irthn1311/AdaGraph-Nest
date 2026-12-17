# AdaGraph-Nest R0.5 — Algorithm Design Specification

Ngày 17-12-2026 | DESIGN — đặc tả thuật toán, chưa triển khai native solver R0.5, chưa có kết quả benchmark mới.

## Mục tiêu
Từ R0.4 (23 module, 9 giả thuyết) chuyển sang mô hình toán học, từng bước tìm kiếm, interface, phạm vi đúng đắn và chi phí. Đây là **một hệ thống nhiều thuật toán cạnh tranh và có thể phối hợp**, không phải một thuật toán tự chế cần bảo vệ. Sáu nguyên tắc của chủ dự án trong R0.4 vẫn áp dụng; chi phí/độ chính xác phải đo trên PC và checker chính thức, không suy từ môi trường cloud/CI.

## Đọc theo thứ tự
| File | Nội dung |
|---|---|
| 01 | Mô hình toán học, target, cận và semantics kết quả |
| 02 | Geometry Engine, best-fit checker, robust predicates, candidate domain |
| 03 | Contact construction, motif, pattern, beam, quota |
| 04 | Global/direct, strip, continuous separation và compaction, backend adapters |
| 05 | Conflict graph, capacity flow, local finite solver, release/reinsert |
| 06 | Adaptive Decision Controller, statistical/learned policy, HPC |
| 07 | Thuật toán end-to-end, profile, lifecycle, stop/recovery |
| 08 | Complexity, interfaces, test and PC implementation plan |
| 09 | Nguồn, audit design, decision ledger, checklist phản biện R0.6 |
| 10 | Bản đọc nhanh tiếng Việt, diễn giải thuật toán |
| MECHANISM_MATRIX.csv | Cơ chế / phạm vi / đối chứng / vị trí triển khai |
| SOURCE_CONTEXT/ | Sổ nguồn R0.3 và điều lệ R0.4, giữ nguyên scope |
| SHA256SUMS.txt | Kiểm toàn vẹn |

## Những quyết định chính
- Formulation trực tiếp k bộ: q_i*k bản sao của từng loại; goal feasibility, không nhầm max area/max pieces với complete kit. Cùng solver mạnh có thể chạy standalone, là core hoặc cung cấp warm start.
- Tách chứng nhận geometry khỏi mọi search primitive; các surrogate, mẫu hữu hạn, flow không tự chứng nhận được nghiệm toàn cục.
- D0–D6 và E0–E4 giữ theo R0.4; tăng chi tiết thuật toán chứ không khóa thắng. Candidate generator và state contracts thống nhất; không ép external solver chia toàn state.
- Target-k direct, clipped strip, local finite rescue, motif, ALNS và search portfolio đều có pseudocode cụ thể. Flow clique capacity là một relaxation hữu hạn; đưa full finite solver/forward checking làm comparator.
- Cơ chế thích nghi ưu tiên rule/trace/benchmark; học có giám sát/bandit là ứng viên thực sự với labels, loss, masks, budget và policy baseline. Không yêu cầu inference LLM hoặc tự học trong judge.
- Chưa chọn language/binary/backend release, thread count, deadline split, hoặc default thresholds cụ thể vì cần audit PC và protocol. Có các tham số với unit, miền và cách calibration (không khóa một giá trị tùy ý).

## Next R0.6
Independent design review: phản biện formulation, proof scope, geometry parity, phối hợp state, độ khả thi về chi phí, cách tiếp cận mạnh hơn đã biết, evidence plan, điểm chưa thể xác nhận; không dùng novelty độc lập làm gate. Sau đó triển khai parallel workstreams trên PC. Registration là công việc song song, không dùng hạn đăng ký để tự cắt scope.
