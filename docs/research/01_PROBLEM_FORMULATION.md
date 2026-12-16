# 01 — Bài toán, cấu trúc và ràng buộc

## 1. Bài toán thực tế
Nguồn [R01] mô tả một tấm vải L=6000 mm, W=1500 mm, 1000 mẫu train, 6–16 loại, 9–40 mảnh/bộ, polygon đơn 4–96 đỉnh. Cho xoay tự do, cấm lật, khoảng cách giữa mảnh ít nhất 1 mm. Tài liệu đề bài trước đây còn nêu circle, 3–256 đỉnh, dung sai biến đổi 1e-6, 120 giây và cách tính WA; cần kiểm chứng lại với bản thể lệ chính thức/chấm thi; README dữ liệu không chứng minh tất cả chi tiết này. Không suy ra không có circle ở test từ train.

## 2. Mô hình toán
Cho K loại S_i (miền kín của polygon hoặc hình tròn), q_i nguyên dương là số mảnh loại i trong một bộ. A_i là diện tích, A_set=sum_i q_i A_i. A_sheet=9,000,000 mm². Tìm n nguyên không âm lớn nhất sao cho tồn tại các bản sao j=1..n q_i và các pose (t_ij, θ_ij), với θ thuộc [0,2π), t trong R²:
- T_ij(S_i)=R(θ_ij) S_i+t_ij nằm toàn bộ trong C=[0,L]×[0,W].
- det(R)=+1; không reflection (phản chiếu), scaling (co giãn), shear (biến dạng). Nếu circle, góc không ảnh hưởng.
- Với mọi hai bản sao khác nhau, khoảng cách giữa hai miền kín ít nhất δ=1 mm. Không chỉ cấm interior overlap; cần clearance dương.
- Đúng bội số n*q_i và đúng định danh theo output spec. Không có lý do xếp cả bộ thành một cụm vị trí nếu đề không yêu cầu.

WA(n)=A_sheet−n A_set. Với cùng instance, tăng một bộ giảm WA đúng A_set, nên tối đa n tương đương tối thiểu WA. Utilization U=n A_set/A_sheet. Nếu cách phá hòa runtime đã báo cáo đúng theo thể lệ, chỉ so runtime khi n bằng nhau; phải xác nhận aggregation (gộp điểm) và đo đồng hồ chính thức. Không tối ưu diện tích bbox của layout như tiêu chí chính nếu n không đổi; đó chỉ là surrogate (đại lượng dẫn hướng).

## 3. Quan hệ với các bài toán đã biết
- Strip packing (xếp trong dải): tất cả item bắt buộc, một chiều biến đổi; minimize length. Có thể gọi solver cho tập n*q nhưng không trực tiếp giải toàn bài.
- Irregular knapsack (ba lô hình bất quy tắc): tấm cố định và chọn subset giá trị cao. Ở đây subset phải tuân bội số bộ, không tùy ý chọn mảnh to.
- Periodic nesting (xếp theo chu kỳ): tile/motif lặp thường cố định; ở đây repetition là tài nguyên cho heuristic, không bắt buộc dùng bố cục tuần hoàn.
- Feasibility (khả thi) F(n): tồn tại layout cho n bộ. Nếu F(n) đúng thì F(k) đúng với mọi k≤n bằng cách bớt đúng số bản sao mỗi loại. Không cần giữ liên kết dữ liệu giữa các mảnh trong bộ nếu không có ràng buộc vị trí theo bộ.
- F(n) đơn điệu, nhưng thời gian/thành công của heuristic không đơn điệu: thất bại tại n không chứng minh F(n)=false. Chỉ một chứng minh toán/exact solver đầy đủ mới hạ cận trên.

## 4. Bounds (cận)
Cận trên an toàn từ diện tích: floor(A_sheet/A_set). Không cộng bừa area của bounding box (có thể đan xen). Có thể tính cận tăng cường bằng Minkowski dilation: inflate mọi shape bán kính δ/2; nội thất của các shape nở không giao nhau, và nằm trong C⊕disk(δ/2), vì shape gốc nằm trong C. Khi tính được diện tích nở chính xác, n*sum q_i*area(S_i⊕disk) ≤ area(C⊕disk). Cận này chỉ dùng nếu hình học và sai số bảo thủ được chứng minh; đơn giản nhất dùng diện tích gốc. Không trừ wall clearance khi đề chỉ yêu cầu clearance giữa mảnh. Cận dưới là n có layout được kiểm chứng. Gap bound = UB−LB; upper bound này thường lỏng, không dùng để khẳng định gần tối ưu.

Đối xứng: các bản sao cùng type hoán đổi mà không đổi objective. Tối ưu trên type cache nhưng kiểm collision trên từng bản sao. Các shape đối xứng quay có thể giảm góc trùng; không nhầm đối xứng phản chiếu (cấm flip). Cùng polygon hình học không tự động cho phép đổi ID nếu output đòi số lượng theo type.

## 5. Hai loại state không được nhập nhằng
Valid incumbent (nghiệm hợp lệ tốt nhất): đầy đủ n bộ, mọi hình học qua validator. Working state (trạng thái tìm kiếm) có thể thiếu mảnh, nằm ngoài hoặc chồng lấn, chỉ dùng làm proposal. Đếm deficit trong một subset đã kiểm tra hợp lệ; nếu working state còn collision thì count hiện diện không phải số bộ khả thi. Một bộ trọn vẹn có thể được lấy bằng cách loại bản sao thừa theo type, nhưng chỉ sau kiểm hình học. Không xuất raw proposal.

## 6. Hồ sơ luật cần khóa trước triển khai
- Exact schema input/output, góc độ hay radian, tâm tham chiếu, ID và order vertices, float tolerance.
- Circle representation; polygon lỗ có xuất hiện không; chấp nhận contact đúng 1 mm hay >1; có wall gap không.
- Time limit 120s/instance đã nêu trước đây: xác định có gồm tải model, parse/compile, startup, validate/export, process child không; CPU/RAM/thread, OS, offline.
- Metric WA, runtime tie và cách tổng hợp nhiều instance; xử lý invalid/timeout, n=0.
- Quy định dùng thư viện bên ngoài, solver, model pretrained/training data, internet, bản quyền.
Chừng nào chưa khóa, ghi O; không gửi bài thi theo schema nội bộ.
