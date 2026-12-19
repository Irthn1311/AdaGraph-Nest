# Native verifier trong admission

## Hợp đồng và qualification

`v063_verify_worker` chạy trong Job riêng với deadline xác định. Chế độ hybrid giữ parser, fit, wall, cách duyệt cặp, thứ tự lỗi, quota và WA của R0.7. DLL ABI v1 chỉ trả chứng nhận đủ khoảng cách cho từng cặp. Giá trị không xác quyết được chuyển sang predicate exact. DLL thiếu, sai hash, sai ABI và lỗi FFI bắt được chuyển sang Python reference. Một tiến trình bị dừng hoặc chưa có token hợp lệ khi lease hết hạn không thể sinh commit. Harness kiểm lại output cuối bằng oracle Python độc lập.

### Kiểm tra bộ lọc fixed-point

- Mỗi tọa độ được lấy sàn trên lưới `10⁶` tick/mm. Điểm nội suy trên một cạnh dịch dưới `√2` tick. Lưỡng biên dịch dưới `2√2` tick, nên dư 3 tick đủ cho bước lượng tử hóa. Ngưỡng còn cộng bán kính chính xác và `ceil` sai số enclosure của hai fit.
- Kiểm tra AABB là điều kiện đủ theo một trục. Nếu chưa đủ, phép thử dấu kiểm điểm đồng tuyến và cạnh giao. Khoảng cách từ một điểm tới cạnh phân nhánh theo tích vô hướng tại đầu, cuối hoặc phần chiếu bên trong. Đoạn co thành điểm vào nhánh đầu. `contains` xét cả điểm nằm trên biên và đếm chẵn lẻ cho polygon lõm.
- Chứng nhận biên đủ tách giữ cho hai biên không chạm trong phép nội suy theo đỉnh giữa hình fitted và lưới. Khi đó quan hệ chứa cũng giữ qua nội suy. Python vẫn kiểm mọi ca C++ không xác quyết được, kể cả trường hợp bị lượng tử hóa làm mất khả năng chứng nhận.
- Với trần của ABI, trị tuyệt đối tích có hướng không vượt `2·6000000002·1500000002`. Bình phương lớn nhất dưới `2¹²⁸`. Tích `gap²·segment_length²` cũng dưới `2¹²⁸`. Phép nhân thực hiện ở kiểu 128 bit và tọa độ đã qua guard trước khi tạo cạnh.

Đối chiếu độc lập trên code đã khóa xác nhận parent chỉ nhận token sau khi tiến trình verifier thoát mã 0, Job dọn xong và hash candidate, digest bài toán, quota, WA đều khớp trong lease. Khi verifier đã ghi token rồi bị cắt, kết quả vẫn chịu gate tiến trình. Ba arm hybrid của C3 pin cùng DLL đã được build lại byte-for-byte ở A2. SHA-256 của DLL và source cục bộ khớp bằng chứng A2, còn runtime đo variant thực qua receipt worker. [Build A2](../../V062/A2/NATIVE_VERIFIER_PERFORMANCE.md) · [Provenance A3](BUILD_PROVENANCE.json)

Trace dispatch ghi verifier được yêu cầu. Receipt ghi variant thực, kể cả khi loader hoặc FFI phải chuyển hẳn sang reference. Số cặp được native chứng nhận cần counter của lượt có profiling. Parent dùng certificate đầu tiên chuyển được sang wire. Adapter còn có thể thử snapshot khác nếu verifier từ chối certificate và lease còn đủ. Vì vậy, các phép so để tách ảnh hưởng verifier giữ cố định vị trí admission.

## C2 admission · 20 ca, 30 giây

| Arm | Bộ | WA m² | Lượt verify | Timeout verify | Wall verify trung vị | P95 |
|---|---:|---:|---:|---:|---:|---:|
| Cardinal-Direct A1 | 351 | 45.028836 | 97 | 8 | 2.823 s | 5.791 s |
| Adapter reference | 351 | 45.028836 | 98 | 9 | 2.790 s | 5.935 s |
| Adapter hybrid | 368 | 39.782944 | 99 | 0 | 0.846 s | 1.582 s |
| Parent reference | 351 | 45.028836 | 97 | 8 | 2.809 s | 5.843 s |
| Parent hybrid | 368 | 39.782944 | 100 | 1 | 0.829 s | 1.441 s |

Cả 100 lượt có kết quả hợp lệ, chạy cùng lớp P-core và seed `306321`. Hybrid thắng 9, hòa 11 ở cả hai vị trí admission. So với parent reference, parent hybrid có 157 so với 130 action và 99 so với 89 action tăng quota. Trung vị thời điểm đạt kết quả tốt nhất giảm từ 16,090 xuống 11,612 giây. Mỗi cấu hình hybrid giảm tổng WA 5,245892 m², tương ứng 11,65% so với A1 trong panel này.

Rà lại 26 lượt verify bị cắt trong ledger tìm được 9 cặp input–candidate khác nhau. Oracle hậu kiểm đủ quota ở cả 9 cặp. Chúng vẫn giữ nguyên trạng thái và điểm theo deadline gốc. [Bằng chứng C2](EXPERIMENT_LEDGER/README.md) · [Chi tiết fit/wall và replay](FIT_WALL_ACCELERATION.md)

## Admission đo trong C3

Cardinal-Direct A1 có 259/644 lượt verify bị timeout, wall trung vị 6,026 giây. Hybrid warm-angle có 5/344 timeout, wall trung vị 0,713 giây. Cả 339 lượt verify hoàn tất của arm này ghi effective variant là hybrid-fit. Số lượt verify và kích thước candidate thay đổi theo tiến độ tìm kiếm. Đối chứng cùng vị trí và coordinator ở C2, C4 tách riêng ảnh hưởng của bộ xác minh. [C3](INTEGRATED_120S_RESULTS.md) · [C4](CONTROLLED_REPLAY.md)
