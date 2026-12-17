# AdaGraph-Nest — R0.4 | Thiết kế kiến trúc toàn hệ thống

**Ngày:** 17-12-2026  
**Trạng thái:** DESIGN — kiến trúc ứng viên, chuẩn bị thiết kế thuật toán R0.5, chưa triển khai solver R0.4.  
**Mục tiêu:** tối đa số bộ chi tiết hợp lệ trên tấm nguyên liệu theo đề IT Hackathon 2026; giảm diện tích thừa và tối ưu thời gian trong giới hạn đánh giá. Không tự biến yêu cầu hackathon thành yêu cầu novelty của một công trình khoa học độc lập.

## Quyết định trung tâm
R0.4 thống nhất một kiến trúc dùng chung các hợp đồng dữ liệu, bộ kiểm hình học, bộ quản lý số bộ và thời gian, nhưng **không ép tất cả cơ chế chạy trong một lần giải**. Các hướng thiết kế R0.3 X1–X4 tồn tại dưới dạng solver/profile có thể chạy riêng hoặc dùng như module; X5 là bao kiến trúc tích hợp, không phải tuyên bố thắng. Dùng công nghệ đã biết có chất lượng cao, kể cả đối chứng mạnh, nếu phù hợp đề và giấy phép. Không lấy giới hạn phần cứng của môi trường khảo sát làm giới hạn thiết kế cuối.

## Đọc theo thứ tự
| Tệp | Nội dung |
|---|---|
| 01_RESEARCH_CHARTER_AND_REUSE.md | Sáu nguyên tắc của chủ dự án, cách chọn/reuse cơ chế, phân kỳ khám phá–kiểm chứng–công bố |
| 02_SYSTEM_ARCHITECTURE.md | Sơ đồ toàn hệ thống, lớp điều khiển, engine, biên an toàn, cách chạy cạnh tranh/hợp tác |
| 03_DATA_CONTRACTS_AND_INVARIANTS.md | Các thực thể và interface thống nhất, độ tin cậy, invariant, output |
| 04_SEARCH_AND_STATE_ORCHESTRATION.md | Quy trình tìm nghiệm, giữ quota, sửa trạng thái, ví dụ capacity |
| 05_CONTROL_RUNTIME_AND_HPC.md | Quản lý thời gian, parallelism, tài nguyên, policy thích nghi |
| 06_ALTERNATIVES_AND_INTEGRATION.md | So sánh X1–X5, cách tương tác, các giả thuyết có thể bác bỏ độc lập |
| 07_IMPLEMENTATION_BLUEPRINT_AND_R05.md | Workstream, cấu trúc mã dự kiến, test và kế hoạch PC, đầu ra R0.5 |
| 08_DESIGN_DECISIONS_AND_RISKS.md | Sổ quyết định, audit thiết kế ban đầu, giới hạn chứng cứ và rủi ro |
| MODULE_REGISTRY.csv | Danh mục module và trạng thái |
| HYPOTHESIS_LEDGER.csv | Cơ chế, giả thuyết, đối chứng, điều kiện xem xét lại |
| SOURCE_CONTEXT/ | Bản sao sổ nguồn và claim ledger R0.3 (không phải survey mới) |
| SHA256SUMS.txt | Kiểm toàn vẹn gói thiết kế |

## Những gì đã có và chưa có
- P0/P1 cung cấp nguyên mẫu khảo sát có dữ liệu tái sử dụng; không phải kết quả thi hay kiểm chứng tổng quát.
- R0.1–R0.3 và phản biện Astra là nguồn nền tảng. R0.4 không lặp survey 33 nguồn; kế thừa sổ nguồn và ledger R0.3, phân biệt phương pháp có trước với giả thuyết tích hợp.
- Không có thử nghiệm mới, không tuyên bố thuật toán tích hợp tốt hơn, không chốt framework/lang/backend hay cấu hình máy PC khi chưa kiểm.
- Chưa đăng ký; hồ sơ đăng ký và quy định cuộc thi cần xử lý song song, không dùng hạn đăng ký làm lý do loại bỏ cơ chế.
- Gói R0.4 là bản thiết kế riêng tư; không tự công bố mã/thiết kế trên repository public. Việc tách public/private không thay thế yêu cầu khai báo nguồn và luật cuộc thi.

## Thước đo thành công của R0.4
1. Mỗi engine trả được cùng một loại nghiệm và trao đổi trạng thái mà không thay đổi semantics của đề.
2. Những gì được chứng minh đúng theo phạm vi mô hình không bị lẫn với heuristic, proxy và kết quả pilot.
3. Có đường chạy tối thiểu hợp lệ không phụ thuộc học máy hoặc external API; có đường chạy mở rộng cho cơ chế mạnh.
4. Từng giả thuyết có đối chứng công bằng và khả năng được mở lại khi có bằng chứng mới.
5. Có thiết kế lớn đủ nhìn toàn cục trước khi xây dựng trên PC; không đồng nhất tiến độ với tốc độ viết mã tay.
