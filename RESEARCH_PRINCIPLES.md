# Nguyên tắc nghiên cứu AdaGraph-Nest

Tám nguyên tắc thống nhất:

1. Bác bỏ một giả thuyết không đồng nghĩa bác bỏ toàn bộ hướng nghiên cứu.
2. Tính mới không nhất thiết đòi hỏi mọi thành phần thuật toán chưa từng xuất hiện.
3. Nếu gặp đối chứng mạnh hơn, đánh giá khả năng tận dụng và cải tiến thay vì chỉ coi nó là lý do dừng.
4. Định kỳ quay lại thiết kế ban đầu để tìm cơ hội bị bỏ sót.
5. Phân biệt khám phá, kiểm chứng và công bố; không áp mọi yêu cầu publication ngay từ exploration.
6. Không cố cứu thuật toán bằng mọi giá, cũng không từ bỏ khi bằng chứng chưa đủ.
7. Ưu tiên kết quả của bài toán thực tế và cuộc thi hơn trung thành với tên thuật toán hoặc kiến trúc.
8. Đo để tìm cơ hội cải tiến trước, đo để xác nhận sức mạnh hệ thống sau.

## Quy ước thực nghiệm

- Correctness là contract; solver/engine/policy là ứng viên, không phải thành phần bắt buộc.
- Thất bại heuristic không chứng minh bất khả thi. Cận chứng nhận phải nêu mô hình và phạm vi.
- BKS là nghiệm tốt nhất quan sát được đã kiểm; không đồng nghĩa optimum.
- Tách sampling dùng để phát triển và holdout để xác nhận; không dùng test identity hay BKS lookup trong solver.
- Dùng same input/seed/budget/resource/checker để đối chứng, giữ cả lỗi và số liệu âm.
- Không tự giảm mục tiêu nghiên cứu theo tốc độ làm tay; khai thác AI và tài nguyên có kiểm soát.
- Không biến novelty, số test, số tính năng hoặc số benchmark thành mục tiêu thay cho WA hợp lệ.

Xem [R0.7 blueprint](research/r07/00_READ_FIRST.md) và [A0–A1 design](experiments/V061/A0-A1/A2_A5_DESIGN.md).
