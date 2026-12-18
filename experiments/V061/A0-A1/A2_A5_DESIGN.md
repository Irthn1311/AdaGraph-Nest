# Thiết kế A2–A6 sau ADA-DO-01

Mọi phép so lấy nghiệm đã qua verifier, số bộ, WA và ngân sách đầu cuối làm cơ sở. Các cổng dưới đây hướng dẫn vòng nghiên cứu sau A0–A1. Dữ liệu development phục vụ lựa chọn, holdout giữ riêng đến khi khóa cấu hình.

| Giai đoạn | Giả thuyết và cách kiểm tra | Điều kiện phát triển tiếp |
|---|---|---|
| A2 · Native PackingSolver | So engine và miền góc độc lập. Thử sử dụng biến thể theo nhóm số type, số bản sao và độ lõm. Tách thời gian tạo instance, stack tiến trình, search, certificate và verifier. Kiểm tra tác động của budget cardinal và một lần kiểm định độc lập ở điểm admission. | Thắng WA ghép cặp hoặc đạt cùng điểm với thời gian tốt hơn. Nêu rõ nhóm cải thiện, lỗi cleanup và các ca thoái hóa. |
| A3 · Geometry và bounds | Dùng containment, hướng rộng tối thiểu, chiếu đĩa và khoảng trống còn lại để chọn target và hỗ trợ D4/D5. Chỉ nâng `U` từ cận đủ chứng minh. Dùng đầu mút số bảo thủ cùng quy ước clearance của verifier. | Kiểm chứng trên fixture biên và các case census có gap lớn. Báo chi phí tính cận riêng. Tập hữu hạn cần lưu rõ phạm vi chứng nhận. |
| A4 · Trạng thái chung và LNS | Ghép hai làn thử nghiệm gồm trao đổi `k` đã xác minh và chuyển bố cục có thể di chuyển nếu API hỗ trợ. So với cold, khóa một tập con, D6 nguồn cùng engine, và warm khởi tạo trên cùng target. Với LNS, hủy theo cụm kẹt hoặc bottleneck loại mảnh. | Đo gain theo wall time và tỷ lệ nghiệm qua verifier. Giữ nguyên output byte của incumbent khi chuyển trạng thái thất bại. Tách lợi ích từ preprocessing, nghiệm khởi tạo và tiếp diễn search. |
| A5 · Quyết định thích nghi | Thu E2 có propensity trên cùng menu của đối chứng, tập trung vị trí lựa chọn có nhiều engine thực sự khả dụng. Dùng expected verified gain theo chi phí wall time và censoring. Học chỉ trên development, tách nhóm hình học và job. | Có độ phủ trên menu nhiều engine và lợi ích end-to-end trước khi đưa vào mặc định. Với menu thiếu bằng chứng, ưu tiên fallback đã đo. |
| A6 · Ghép hệ thống và qualification | Chọn một cấu hình mạnh sau vòng mẫu phân tầng và repeat seed. Khóa build, checker, ngân sách và lớp tài nguyên trước khi chạy holdout và full1000. | Hết ngân sách vẫn trả incumbent hợp lệ, dọn toàn bộ Job Object, có bằng chứng nguồn pin và quyền sử dụng backend trong cuộc thi. |

## Quy tắc đọc opportunity map

- `L < BKS` chỉ ra cơ hội cụ thể dưới mô hình kiểm định, kèm chi phí và recipe của lời giải BKS.
- `BKS < U` duy trì một vùng chưa biết. Dùng chẩn đoán geometry và anytime để chia tách giới hạn search khỏi cận yếu.
- Native miss, timeout, certificate sai và proof có điều kiện tải lên các nhãn riêng. Không điều chỉnh `U` dựa vào tần suất miss.
- Một nghiệm chỉ cải thiện điểm của lần chạy khi kiểm định và admission hoàn tất trong deadline tương ứng. Nghiệm hồi cứu hữu ích cho thiết kế reserve.

## Câu hỏi cho Astra phản biện

1. Liệu mẫu failure được chọn từ ledger đang thiên về các kit có nhiều chi tiết hay một giai đoạn rung tải trên Windows? Kiểm tra trọng số theo stratum và khả năng lặp qua seed.
2. Xác minh binary có đi đúng nhánh engine yêu cầu. Phân biệt flag được parser nhận, engine nội bộ được gọi và thuật toán thực tế tạo certificate.
3. Với góc continuous, kiểm tra xem tree search tự discretize miền góc hay dùng thực sự các giá trị khác cardinal. Dùng pose từ certificate để đối chiếu trong cả hai trường hợp.
4. Bản prototype reserve có đổi đồng thời ngân sách native, số lần cấp việc và tần suất dọn Job không? Kiểm tra causal contrast theo từng yếu tố.
5. Nếu có PoC warm, kiểm tra cùng object `Instance`, lifetime của `Solution`, quota đủ và vị trí cũ thực sự có thể di chuyển. Kiểm tra chế độ cleanup của wrapper dưới timeout.
6. Soát mọi trường hợp `certified optimal`. Tách bound chứng minh từ BKS quan sát, dữ liệu 300–900 giây và archive hậu kiểm.
7. So sánh chỉ các run cùng ngân sách, seed, verifier và lớp tài nguyên. Điểm incumbent tại 120 giây của một run dài có vai trò mô tả quỹ đạo search.
