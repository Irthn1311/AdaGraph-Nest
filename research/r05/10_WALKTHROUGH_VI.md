# 10 — Bản đọc nhanh bằng tiếng Việt (thuật toán vận hành thế nào)

## 1. Bắt đầu từ mục tiêu, không bắt đầu từ Graph
Giả sử một bộ cần 2 mảnh A, 1 B, 1 C. Nếu mục tiêu k=10, ta phải xếp 20 A, 10 B, 10 C. Có 100 A nhưng thiếu B vẫn không tăng số bộ. Đây là lý do không chỉ maximize số mảnh/diện tích nguyên liệu đã đặt. Thuật toán phải theo dõi inventory (tồn kho số lượng) và deficit (số còn thiếu) từng loại.

Engine D2 có thể giải trực tiếp bài toán feasibility (tìm bố cục thỏa ràng buộc) trên tấm. Engine D3 giải strip packing (xếp trên dải vải, giảm chiều dài) và chuyển về tấm cố định. D0 đặt theo tiếp xúc, D1 tìm mẫu ghép. Chúng là các năng lực độc lập, không phải bắt buộc lần lượt chạy mỗi cái.

## 2. Cách hệ thống tìm vị trí
Mỗi mảnh có tọa độ, góc xoay. Geometry Engine (bộ xử lý hình học) lấy hình dạng gốc, thử các vị trí sát biên, sát mảnh khác ở khe đúng, vùng trống, hoặc theo mẫu tương đối của cặp mảnh. Candidate (ứng viên) là một pose cụ thể, không phải một mảnh. Một loại có thể có hàng trăm ứng viên nhưng chỉ một số tương thích với nhau.

Sử dụng NFP (đa giác không vừa/miền vị trí cấm) để xây dựng biên ứng viên theo góc cố định; cơ chế phụ có thể dùng AABB (hộp bao song song trục), raster (lưới ảnh), Minkowski sum (tổng Minkowski), C-space (không gian cấu hình). Các phép nhanh chỉ có quyền loại trừ nếu chứng minh chiều an toàn. Khi chưa rõ sử dụng phép kiểm chi tiết. Angle cell (ô góc và dịch chuyển) có bán kính sai khác để chứng minh một nhóm góc/vị trí chắc chắn hợp lệ hoặc xung đột; nếu không chứng minh được phải chia nhỏ hoặc coi unknown.

Independent Validator (bộ kiểm chứng độc lập) làm trên tọa độ output, khớp lại phép quay và dời, kiểm tất cả đường biên và khe, đếm chính xác số bộ. Không tin kết quả chỉ vì solver nói đã thành công.

## 3. Cách Pattern và Graph hỗ trợ
Pattern (mẫu ghép) là bố cục tương đối nhiều mảnh đã kiểm cục bộ. Tìm các mảnh cùng/lệch loại có thể lồng vào vùng lõm, lặp theo hàng hoặc mạng. Nếu pattern chứa (2A,1B), k=10 nhưng chỉ còn cần 1A thì không nên đặt nguyên pattern; tháo ra, hoặc tái kế hoạch.
Graph (đồ thị) có ba loại:
- Quan hệ loại mảnh: gợi ý ghép.
- Candidate–Blocker (ứng viên–mảnh cản): nếu đặt một pose này phải tháo những mảnh nào?
- Candidate Conflict (xung đột giữa ứng viên): hai vị trí này có thể đồng tồn tại không?

Clique (nhóm đỉnh xung đột từng đôi) là một nhóm ứng viên chỉ lấy được tối đa một. Max-flow (luồng cực đại) nối các loại mảnh cần thêm tới các clique có ứng viên. Ví dụ thiếu A và B, tất cả vị trí A/B nằm trong một clique chung, thì dù có nhiều pose, chỉ đặt được một mảnh. Luồng không đủ 2 nên **tập ứng viên hiện tại** vô nghiệm. Phải mở thêm vùng/góc hoặc thay mảnh đang giữ. Luồng đủ 2 chỉ vượt kiểm tra cần; còn xung đột giữa clique, nên tiếp tục giải finite exact (tối ưu chính xác trên tập hữu hạn) và kiểm hình học.

## 4. Local repair (sửa bố cục cục bộ)
Giả sử thiếu B, thấy một vị trí tốt của B nhưng bị hai A cản. Ta có thể tháo 2 A, thêm B, giờ lại thiếu 2 A, không phải đã hoàn thành bộ. Thuật toán tạo các ứng viên mới để trả lại A. Có thể giải theo thứ tự, ejection chain (chuỗi đẩy mảnh), hoặc joint insertion (chèn phối hợp nhiều mảnh). Nếu không sửa được, rollback (quay lại bố cục), giữ nghiệm cũ; nếu sửa được và tăng kit, xác nhận nghiệm mới.
Việc dùng đối chứng mạnh hơn như direct solver là một cơ hội: thay vì chỉ so với graph repair, dùng bố cục tốt của direct làm seed (nghiệm khởi tạo), rồi kiểm liệu repair cải thiện được nữa không. Nếu direct độc lập tốt nhất, chọn nó làm lõi.

## 5. Adaptive Decision Controller (bộ điều phối thích nghi)
Quyết định dựa trên thời gian, số bộ đã xếp, số còn thiếu, candidate availability (khả năng có vị trí), độ khó geometry, kết quả gần đây. Bắt đầu rule (luật đơn giản), so với static portfolio (chia ngân sách cố định). Sau khi thu thập trace (nhật ký hành động), thử bandit (lựa chọn hành động có phản hồi) hoặc survival model (mô hình thời gian tới sự kiện) để dự đoán xác suất đạt thêm kit trong thời gian τ. Có thể dùng nhiều solver, nhưng tổng 120s tính từ đầu tới cuối; không phải mỗi solver 120s. Không cần LLM trả từng chữ. Model chỉ hỗ trợ chọn công cụ, không được thay checker hoặc tự vượt giới hạn tài nguyên.

## 6. Điểm kiểm chứng khoa học
Không giả định mẫu ghép, graph hay AI chắc chắn tăng hiệu năng. Từng engine chạy độc lập, cùng tài nguyên; có các profile phối hợp, và đối chứng strong direct thêm cùng số giây. Phân biệt thành công trong một pool hữu hạn với optimum toàn cục. R0.5 chỉ là đặc tả; chuyển sang R0.6 để phản biện trước khi triển khai trên PC. 
