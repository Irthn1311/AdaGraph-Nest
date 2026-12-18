# A2.3 · Preprocessing và search state

Native executable có một request với nhiều slice cùng target. Chế độ restart dựng lại separator; chế độ persistent giữ separator, layout, pair loss, sự kiện và RNG sau mỗi slice. Source seed, `Instance`, target, kiểu xoay và giới hạn Job cố định trong request. Không chuyển cấu trúc search phụ thuộc quota qua `k → k+1`. Template hình học không phụ thuộc quota có thể giữ và tạo lại `Instance` với số bản sao mới. [Nguồn executable](../../../scripts/r07/v062_warm/v062_warm.cpp)

## Phạm vi bộ nhớ

Direct trigonometry lưu loss theo cặp. Guard chặn trên 4.000 placement và dùng tối đa nửa trần Job cho dự toán bảng tam giác `48 × n(n+1)/2` byte. Đây là allowance bảo thủ cho cấu trúc cặp trong prototype; Job Object vẫn áp trần commit toàn cây. Mỗi restart hủy đối tượng cũ trước khi cấp đối tượng mới. Bộ nhớ có đỉnh Job native đo được 8,90 MiB trên pilot; không suy từ pilot sang 4.000 placement.

## Thử preprocessing và persistence

Trên 12 lượt matched persistent/restart, tất cả đạt target và dừng trong slice đầu, chỉ dựng một separator ở mỗi lượt. Trung vị native wall là 0,423 giây cùng persistent và 0,432 giây cùng restart. Phép thử này xác nhận cả hai đường chạy, chưa đo được giá trị tiếp diễn qua ranh giới slice.

Trong loop dựng 24 target, cache template giảm trung vị phần parse từ khoảng 60,6 ms xuống 15,7 ms trên 23 receipt ban đầu. Trung vị toàn native batch quan sát là 1.250,5 ms với parse lặp và 1.384,2 ms với cache. Việc xây lại instance vẫn chiếm phần lớn và mẫu này chưa cho thấy cải thiện toàn batch. Một receipt còn thiếu được giữ trạng thái đang chờ đối chiếu.

Ở tầng Python adapter, lưu đoạn JSON đã mã hóa theo problem, backend và miền xoay cho kết quả **1.056/1.056** byte instance giống nhau trên 44 ca. Trung vị mỗi lần mã hóa 2,369 ms xuống 0,0266 ms sau khi chuẩn bị cache. Tính cả chuẩn bị, tỷ lệ tổng thời gian là **4,66×** trong microbenchmark 8 mục tiêu mỗi block. Số mili giây tiết kiệm nhỏ so với verifier và search; chất lượng 120 giây cần đánh giá riêng.
