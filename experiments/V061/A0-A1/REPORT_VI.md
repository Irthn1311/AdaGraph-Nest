# ADA-DO-01 · A0–A1 · AdaGraph-Nest v0.6.1

## Phát hiện chính

- `cardinal + direct trigonometry` đạt **221 bộ và 31,989472 m² WA** ở 30 giây trên 12 ca development, so với **167 bộ và 50,653073 m²** của Packing v0.6 `bound + orthogonal`. Cả 12 block có WA thấp hơn. Kết quả này thuộc toàn recipe, gồm engine, miền góc và lịch allowance. [Chi tiết prototype](PROTOTYPE_RESULTS.md)
- Trong các lượt khởi chạy mới ở **120 giây**, challenger đạt **246 bộ, 24,672231 m² WA**, so với **214 bộ, 35,366982 m²** của v0.6 và **217 bộ, 34,174606 m²** của quota ladder v0.5. Challenger thắng/hòa/thua **10/2/0** so với v0.6 và **9/3/0** so với ladder. Mức giảm tổng WA lần lượt là 30,24% và 27,81%. Cả 36 lượt qua verifier tham chiếu. [Tổng hợp 120 giây](EXPERIMENT_LEDGER/horizon120.json)
- Ở **300 giây**, challenger đạt **254 bộ, 22,263272 m² WA**. Ladder đạt 242 bộ, 28,028157 m². v0.6 đạt 231 bộ, 31,294109 m². Dưới lịch anytime giữ cùng allowance, factorial 30 giây cho thấy cardinal cải thiện cả auto và direct trên mẫu này. Direct cardinal thắng auto cardinal 4, hòa 7 và thua 1. [Tổng hợp 300 giây](EXPERIMENT_LEDGER/horizon300.json) · [Factorial anytime](EXPERIMENT_LEDGER/anytime-factorial30.json)
- Quota ladder v0.5 vẫn là đối chứng mạnh ở deadline dài. Từ ledger lịch sử, `bound + orthogonal` thắng 120/129 block official ở 15 giây. Tại 120 giây, nó thắng 2, hòa 14 và thua 14 trên 30 block chung. [Performance landscape](PERFORMANCE_LANDSCAPE.md)
- Kiểm định lặp và dọn tiến trình tạo khoảng trống tối ưu cụ thể. Trung vị hai lần kiểm định cộng lại là **4,546 giây** trên 120 hành động có đủ hai receipt. Sáu bố cục kiểm định lại thành công có cùng byte với 12 hành động đã timeout. Bốn lượt lịch sử chịu WA phạt vẫn được giữ nguyên. [Phân rã nút thắt](BOTTLENECK_DECOMPOSITION.md)
- Warm start qua API C++ đã di chuyển incumbent một bộ thành nghiệm hai bộ trên fixture, trong khi cố định pose cũ khiến hai bộ không thể cùng vừa tấm. Sáu fixture mở rộng và hai replay native từ layout development cũng đạt quota mới và qua verifier độc lập. Một trong hai replay thật giữ thiếu hai pose ở khâu khởi tạo. Đợt này xác nhận khả thi và ghi nhận hao hụt khi chuyển layout. [Khả năng warm start](WARM_START_FEASIBILITY.md)

## Phạm vi đã thực hiện

Đối chiếu **3.024 lượt trên 51 pha** từ v0.3–v0.6 với artifact và token. Có 3.015 lượt hợp lệ và chín lượt chịu phạt. Census hình học và cận phủ 1.000 input; số liệu chất lượng lấy theo các cohort đã thực sự khép. Registry khóa 32 ca phân tầng và 12 ca chẩn đoán. Trong 44 ca, 12 ca được chọn cho đo dài. Holdout độc lập giữ riêng. [Danh mục ca development](CASE_REGISTRY.json)

A1 kiểm tra binary thực tại pin `43062ab`, phân biệt domain xoay với lựa chọn engine, xác minh tính khả thi của direct trigonometry có seed và thêm sáu cơ chế thời gian/target độc lập. Bài `factorial12` đủ 60 lượt. Nhà phát triển có thể thử `geometry-discrete` để đề xuất góc từ cạnh trội và các cửa sổ xoay giúp vừa tấm. Góc đề xuất không dùng làm chứng minh bất khả thi. [Audit native](NATIVE_SOLVER_AUDIT.md)

**276/276 lượt benchmark mới** qua verifier R0.7 tham chiếu, gồm cả đầu ra rỗng hợp lệ trong bài fixed-target. Suite tích hợp đạt **549 passed, 25 skipped**. Prefix ở giây 120 của run 300 giây và lượt khởi chạy mới ở 120 giây có nhãn riêng trong ledger. Full-dataset validation 1.000 input tiếp tục tạm hoãn. [Sổ thí nghiệm](EXPERIMENT_LEDGER/README.md)

## Opportunity map và phản biện

- **Góc và lịch quota.** Cardinal và direct đều có tín hiệu ở 30 giây. Xác định mức đóng góp của allowance ở 120 giây và thêm nhóm chỉ vừa được ở góc ngoài cardinal. Giữ ladder và v0.6 để kiểm chứng trên ca development chưa dùng chọn challenger.
- **Verification và cleanup.** Ưu tiên một đường admission do coordinator kiểm soát, đo tail latency theo số chi tiết và giữ commit đúng byte. Đo lại timeout và cleanup bằng đối chứng ghép cặp.
- **Seed và local repair.** So cold với seed có thể di chuyển cho `k → k+1`, ghi nhận pose giữ được, pose bị thay và thời gian tiêu tốn ở từng bước. BKS trên 12 ca dài đều thấp hơn cận chứng nhận, với khoảng cách trung vị 4,5 bộ ở cả hai tier. 0/12 có chứng minh tối ưu theo mô hình R0.7. [Headroom và BKS](EXPERIMENT_LEDGER/headroom.json)

Các so sánh strip packing, số bin và số bộ giữ phạm vi riêng. A2–A6 có các cổng đo chất lượng, chi phí chuyển trạng thái, hỗ trợ menu và qualification. Astra cần kiểm tra sai lệch lấy mẫu, nhánh native thực sự tạo nghiệm, độ bền của đối chứng v0.5 ở 120 giây, tính đúng khi chuyển pose giữa hai `Instance`, và các chứng nhận `L = U`. [Ma trận tài liệu](LITERATURE_MECHANISM_MATRIX.md) · [Thiết kế A2–A6 và câu hỏi cho Astra](A2_A5_DESIGN.md)

## Trạng thái bằng chứng

Các kết quả so chất lượng ở trên dùng một seed và tập chẩn đoán development. Ladder chạy ở đợt riêng, khớp CPU mask và ngân sách ngoài, với tải đồng thời khác. So thời gian giữa hai đợt chỉ mang tính mô tả. Warm start có bằng chứng correctness trên fixture và hai bố cục development, còn hiệu quả so với cold cần ablation. Holdout chưa dùng trong A0–A1. Tình trạng bộ chấm chính thức và quyền sử dụng backend trong cuộc thi vẫn cần xác minh riêng.
