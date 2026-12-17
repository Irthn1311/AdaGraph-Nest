# 10 — Bản đọc nhanh cho chủ dự án
AdaGraph-Nest giải bài toán lập sơ đồ cắt vải. Một bộ quần cần các mảnh theo số lượng xác định; nhiều vải đã lấp đầy không có nghĩa nhiều bộ hoàn chỉnh. Hệ thống phải tăng số bộ, không chỉ tăng mật độ. 
**Ví dụ minh họa (không phải benchmark):** một bộ cần hai A, một B, một C. Tìm được 5 bộ. Thử mục tiêu 6. Một bố trí dạng dải có 12A, 6B, 6C nhưng quá dài; cắt cửa sổ giữ 12A,5B,6C (5 bộ đủ). Thiếu một B. Để chèn B, có thể dỡ 2 A rồi thêm B; lúc đó 10A,6B,6C thiếu 2 A. D4 sửa thêm hoặc D5 chọn cùng lúc giữ/thay các vị trí. Không cố giữ mọi mảnh cũ; D6 có thể dịch nhiều mảnh liên tục. Nếu graph/flow phát hiện thiếu chỗ trong tập vị trí đang thử, mở rộng góc/vùng -> tập ứng viên mới; không chứng minh 6 bộ là không thể. Cùng lúc D2 có thể tìm được 7 bộ bằng giải trực tiếp. Mọi đề xuất phải qua checker nội bộ độc lập, khi 7 đã được commit thì 6 không thay thế kết quả. 
## 7 engine, không phải bảy bước bắt buộc
- D0: Contact Construction (dựng bằng vị trí tiếp xúc), nhanh tạo bố trí từ hình gốc.
- D1: Motif Construction (dựng bằng mẫu ghép) tận dụng mảnh bổ trợ/rập lặp, tách mẫu khi cần.
- D2: Direct Feasibility (tìm trực tiếp trên tấm), đúng mục tiêu k, có thể mạnh nhất.
- D3: Strip Packing (nén bố trí dải), tạo nghiệm rồi nén/trim/sửa nếu quá dài.
- D4: Local Repair (sửa cục bộ) theo thiếu hụt + vật cản.
- D5: Finite Optimization (tối ưu trên miền hữu hạn) giữ/thay vị trí với quota và xung đột; chỉ chứng minh trong miền đang xét.
- D6: Continuous Optimization (tối ưu liên tục), dịch/xoay cùng lúc, độc lập hoặc lai.
Bộ điều phối E0–E4 từ cấu hình tĩnh đến rule/bandit/học, chọn engine/đích/nguồn dưới ngân sách; nếu học không thắng, dùng policy đơn giản. Graph là mô hình quan hệ để giảm tìm kiếm vô ích, không phải model dự báo chắc chắn. Geometry và verifier làm trọng tài.
## Điều mới trong R07 (thay đổi thiết kế, không claim công trình đầu tiên)
1. Full cross-target reuse: có thể nối thêm đủ bộ rồi nén dải thay vì phải start lại. Cold vẫn đối chứng.
2. Keep-or-replace: tối ưu các vị trí cũ và mới cùng lúc, đếm số vị trí cũ mất ở kết quả, không số lần tháo.
3. Checker trên bytes: bộ giải báo thành công chưa là nghiệm; check đúng hình gốc và byte xuất.
4. Supervisor: ngừng cấp công việc mới vẫn nhận kết quả còn kịp, sau đó chốt & xuất.
5. Graph scoped: kết quả âm chỉ có phạm vi F/P/k/policy, không loại toàn bộ mục tiêu.
6. Cận hull perimeter từ lý thuyết: R06 4/12 cận hạ 1, chưa đạt cận, không khẳng định tiết kiệm thời gian.
## Sau R07
Giai đoạn khảo sát tổng quát kết thúc tại đây, nhưng lý thuyết có thể cập nhật từ kết quả. Đưa hợp đồng qua PC, kiểm bộ giải và checker, triển khai song song các lane, thử nhanh real-scale rồi kiểm chứng nghiêm. Không dùng hosted CI để tuyên bố 120s đáng tin hoặc giá trị thắng cuộc. S1 dự thảo đi song song, chủ dự án điền A và kiểm BTC. Nếu engine ngoài mạnh hơn, tận dụng theo quyền và ghi rõ đóng góp; không cứu thuật toán vì tên dự án. 
