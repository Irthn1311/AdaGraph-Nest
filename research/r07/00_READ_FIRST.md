# AdaGraph-Nest R0.7 — Contract Repair & Integration Blueprint
**17/12/2026 · APPROVED DESIGN DIRECTION / SPECIFICATION · Chưa triển khai native production solver**
Chủ dự án đã duyệt bắt đầu R0.7. Đây là phiên bản hợp nhất cuối của giai đoạn chuẩn bị lý thuyết trước khi chuyển sang PC. Không phải chốt thuật toán thắng, không cấm cải tiến sau dữ liệu. R0.7 supersedes các hợp đồng mâu thuẫn ở R0.5; R0.3–R0.6 là lịch sử và nguồn nghiên cứu, không xóa. Không tự thu hẹp dự án theo hạn đăng ký, không dùng CI/cloud làm chứng minh giá trị sản phẩm.

## Bài toán & định hướng
Tấm vải 6000×1500 mm, khe mảnh 1 mm, mảnh đa giác đơn (lõm được) hoặc đĩa, xoay liên tục không lật. Một bộ cần đúng q_i bản sao mỗi loại. Tối đa hoàn chỉnh k bộ; nhiều test cộng WA từng test. AdaGraph-Nest là hệ thống tối ưu có kiểm định độc lập, nhiều engine mạnh cạnh tranh và tùy chọn chuyển giao trạng thái; không phải bắt buộc mọi engine, graph hoặc AI học trong pipeline. Mục tiêu nghiên cứu hệ thống là tận dụng nghiệm khi tăng k, khai thác mẫu ghép, sửa cục bộ, continuous/global, graph finite, điều phối thích nghi và geometry/HPC.
 
## Bản đồ đọc
| File | Vai trò |
|---|---|
| 01_ARCHITECTURE_AND_DATAFLOW.md | Trục A–F, sơ đồ toàn hệ, module ownership, profiles |
| 02_MATH_GEOMETRY_VERIFIER.md | Formulation, cận an toàn, forbidden open, checker, policy, byte |
| 03_STATE_TARGET_AND_SUPERVISOR.md | State/target, cross-target, IPC, deadline/commit |
| 04_GLOBAL_CONSTRUCTION_AND_CONTINUOUS.md | D0/D1/D2/D3/D6, seed/motif/strip/continuous |
| 05_GRAPH_FINITE_AND_REPAIR.md | D4/D5, scope, cut/flow/SCC, net positions |
| 06_ADAPTIVE_INTELLIGENCE_AND_HPC.md | E0–E4, reward, cost, learning controls |
| 07_PC_INTEGRATION_AND_EVIDENCE.md | Workstreams, ABI, experiment matrix, readiness & practical handoff |
| 08_S1_DRAFT_AND_COMPLIANCE.md | Bản dự thảo S1, không đăng ký thay người dùng |
| 09_R06_RESOLUTION_AND_OPEN_QUESTIONS.md | 33 quyết định C, 45 findings mapping, điều kiện mở lại |
| 10_WALKTHROUGH_VI.md | Tóm lược có ví dụ minh họa cho chủ dự án |
| contracts/ | Versioned data contract và module/mechanism/experiment/capability registries |
| fixtures/ | T01–T30 spec + illustrative tiny fixtures; không phải test solver đã chạy |
| context/ | R06 decision, sources, official text extracts, compact historical summary |
| SHA256SUMS.txt | Toàn vẹn gói |

## Quy tắc ưu tiên và trạng thái
Correctness contract = bắt buộc khi triển khai. Engine/profile = ứng viên cạnh tranh. Proof scope = chỉ trong giả thiết đã ghi. Capability = phải pin/build/probe; không suy từ tên library. Evidence = DESIGNED / DERIVED_CONDITIONAL / RECOMPUTED_HISTORICAL / DOC_SCOPED / IMPLEMENTED_UNVERIFIED / PC_VERIFIED / JUDGE_VERIFIED (không nâng trạng thái chỉ vì file tồn tại). 90% ý tưởng có thể giữ để khám phá mà không buộc đưa vào bài nộp. H1–H9 giữ, thêm cross-target và net-position probes; chạy nhanh bằng AI nhưng đo thực tế với ngân sách công bằng.
 
## Khi qua PC
Đọc 01/02/03 và contracts trước, sau đó phân W0–W9 trong 07. Khởi tạo private working tree/implementation branch theo quyền; kiểm toolchain, tài nguyên, runner, checker, giấy phép. Không phải triển khai lần lượt mọi module mới được nhìn kết quả: chạy các lane độc lập và tích hợp qua schema. Ưu tiên đường end-to-end nhỏ để kiểm hợp đồng, nhưng song song xây kiến trúc lớn. Không mặc định phải loại engine trước khi thực nghiệm. Có thể thay core bằng đối chứng mạnh nhất. Thực tế PC còn tùy thông số máy và nguồn dữ liệu.
 
## Tuyên bố giới hạn
Không solver/benchmark mới, không training, official checker parity chưa có, không chọn final profile hay cấu hình thời gian. Chỉ có bằng chứng P0/P1 và re-audit R06. Gói này đủ làm bản thiết kế/brief triển khai, không đủ để tuyên bố thắng cuộc thi. S1 là dự thảo nội dung, thiếu thông tin thành viên và xác nhận BTC. Không cập nhật GitHub công khai hoặc nộp hồ sơ trong R0.7.
