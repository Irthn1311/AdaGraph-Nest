# A3–A5 · Nền tảng sau A2

## A3 · Geometry và Mathematical Intelligence

1. Ưu tiên native narrowphase: giữ ABI batch và cổng kiểm định độc lập. Đo nhóm gần clearance, đa giác lõm, đĩa và bố cục có nhiều pair fallback. Khi C++ xử lý được phần lớn pair, rà lại fit/wall của Python vì đó trở thành stage lớn nhất trong replay.
2. Xây hợp đồng từ layout wire đã kiểm sang trạng thái D4/D5. Kiểm round-trip của từng pose và biến trạng thái gần biên thành đề xuất repair có giới hạn. Cần tách ba trường hợp: cặp thực sự va chạm, predicate search bảo thủ, và lỗi phục hồi frame.
3. Tận dụng bounds và vùng được phép để chọn item/góc. Cận liên tục có chứng minh mới được thay đổi `U`. Kết quả của pool hữu hạn và một miền góc có phạm vi riêng.

## A4 · Shared-state Hybrid Search

1. Phân loại trạng thái theo `verified wire`, `mutable seed` và `near-feasible working layout`. Giữ exact-byte incumbent ở coordinator. Chuyển trạng thái thường xuyên khi chi phí import, hỗ trợ góc và chất lượng đầu vào phù hợp.
2. Thử cold, movable full, selective và destroy cùng binary, rotation menu, target và resource. Khi đã có seed mạnh, kiểm tra khả năng đổi target hoặc dịch khối cứng cùng các mảnh blocker. Dùng các ca có headroom và thêm counterexample ổn định từ registry.
3. Tách reuse template, reuse collision metadata và giữ separator cùng target. Đo persistence trên những target thực sự chạy qua nhiều slice. Khi sang quota khác, tạo lại cấu trúc phụ thuộc số placement và so với dựng hoàn toàn mới.
4. Nối D4/D5 frontier và D6 batch sau khi repair có bằng chứng dương trên layout thực. Ưu tiên phép đo thay thế một action cụ thể trong plateau, với đối chứng dùng lại thời gian đó cho engine đương nhiệm.

## A5 · Decision Intelligence

1. Exploration theo menu hỗ trợ locale: cardinal-first, selective widening, retry, warm và repair đều cần schema action/seed/resource chung. Ghi thời điểm đã có thông tin, thời điểm biết verdict và censor khi action bị cắt.
2. Quyết định theo gain qua verifier và thời gian còn lại. Mô hình học phải so với static cùng menu, có coverage, hiệu chỉnh bất định và fallback rõ ràng. Lớp học không được đọc BKS theo input khi solver đang chạy.
3. Chuẩn bị qualification độc lập khi đã chốt config. Giữ holdout tách development, xác nhận checker chính thức và tính hợp lệ của backend, rồi cân nhắc mở lại full1000 theo roadmap.
