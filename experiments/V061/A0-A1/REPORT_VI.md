# ADA-DO-01 · A0–A1 · AdaGraph-Nest v0.6.1

## Phát hiện chính

- `cardinal + direct trigonometry` đạt **221 bộ và 31,989472 m² WA** ở 30 giây trên 12 ca development, so với **167 bộ và 50,653073 m²** của Packing v0.6 `bound + orthogonal`. Cả 12 block có WA thấp hơn. Kết quả này thuộc toàn recipe, gồm engine, miền góc và lịch allowance. [Chi tiết prototype](PROTOTYPE_RESULTS.md)
- Quota ladder v0.5 vẫn là đối chứng mạnh ở deadline dài. Từ ledger đã lưu, `bound + orthogonal` thắng 120/129 block official ở 15 giây, nhưng tại 120 giây chỉ thắng 2, hòa 14 và thua 14 trên 30 block chung. Vòng mới giữ cả hai baseline và đo forecast dài trên cùng 12 ca. [Performance landscape](PERFORMANCE_LANDSCAPE.md)
- Kiểm định lặp và dọn tiến trình tạo khoảng trống tối ưu cụ thể. Trung vị hai lần kiểm định cộng lại là **4,546 giây** trên 120 hành động có đủ hai receipt. Sáu bố cục kiểm định lại thành công có cùng byte với 12 hành động đã timeout. Bốn lượt lịch sử chịu WA phạt vẫn được giữ nguyên. [Phân rã nút thắt](BOTTLENECK_DECOMPOSITION.md)
- Warm start qua API C++ đã di chuyển incumbent một bộ thành nghiệm hai bộ trên fixture, trong khi cố định pose cũ khiến hai bộ không thể cùng vừa tấm. Sáu fixture mở rộng và hai replay native từ layout development cũng đạt quota mới và qua verifier độc lập. Một trong hai replay thật giữ thiếu hai pose ở khâu khởi tạo. Đợt này xác nhận khả thi và ghi nhận hao hụt khi chuyển layout. [Khả năng warm start](WARM_START_FEASIBILITY.md)

## Phạm vi đã thực hiện

Đối chiếu **3.024 lượt trên 51 pha** từ v0.3–v0.6 với artifact và token. Có 3.015 lượt hợp lệ và chín lượt chịu phạt. Census hình học và cận phủ 1.000 input; số liệu chất lượng lấy theo các cohort đã thực sự khép. Registry khóa 32 ca phân tầng và 12 ca chẩn đoán. Trong 44 ca, 12 ca được chọn cho đo dài. Holdout độc lập giữ riêng. [Danh mục ca development](CASE_REGISTRY.json)

A1 kiểm tra binary thực tại pin `43062ab`, phân biệt domain xoay với lựa chọn engine, xác minh tính khả thi của direct trigonometry có seed và thêm sáu cơ chế thời gian/target độc lập. Bài `factorial12` đủ 60 lượt. Nhà phát triển có thể thử `geometry-discrete` để đề xuất góc từ cạnh trội và các cửa sổ xoay giúp vừa tấm. Góc đề xuất không dùng làm chứng minh bất khả thi. [Audit native](NATIVE_SOLVER_AUDIT.md)

Đo 120 giây mới tách khỏi checkpoint giây 120 của run dài. Đợt 300 giây dùng tìm headroom và hướng thiết kế, với kết quả lưu theo budget riêng. Bảng paired khi đóng pha có trong sổ thí nghiệm. Không khởi động lại cohort 1.000 input v0.6. [Sổ thí nghiệm](EXPERIMENT_LEDGER/README.md)

## Opportunity map và phản biện

Ưu tiên xác định phần lợi ích nào đến từ direct trigonometry, miền cardinal và allowance lớn hơn 2,6 giây. Làn thứ hai kiểm tra reserve theo chi phí verifier và admission một lần ở điểm coordinator. Làn thứ ba dùng seed có thể di chuyển cho `k → k+1` trên ca có headroom, so với cold cùng tài nguyên và kiểm tra tỷ lệ pose thực sự được giữ.

Các so sánh strip packing, số bin và số bộ giữ phạm vi riêng. A2–A6 có các cổng đo chất lượng, chi phí chuyển trạng thái, hỗ trợ menu và qualification. Astra cần kiểm tra sai lệch lấy mẫu, nhánh native thực sự tạo nghiệm, độ bền của đối chứng v0.5 ở 120 giây, tính đúng khi chuyển pose giữa hai `Instance`, và các chứng nhận `L = U`. [Ma trận tài liệu](LITERATURE_MECHANISM_MATRIX.md) · [Thiết kế A2–A6 và câu hỏi cho Astra](A2_A5_DESIGN.md)

## Trạng thái bằng chứng

Checkpoint này ghi các pha đã đóng và các phép đo đang nối tiếp. Kết luận cạnh tranh ở 120 giây chờ cả challenger và quota ladder v0.5. Hiệu quả của warm start so với cold cần ablation. Phép đo dùng verifier R0.7 tham chiếu. Tình trạng bộ chấm chính thức và quyền sử dụng backend trong cuộc thi vẫn cần xác minh riêng.
