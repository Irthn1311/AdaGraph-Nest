# Kết quả prototype A1

## A1.2 · Tách miền góc và cơ chế native

Mỗi block gồm cùng input, quota, seed `106101`, slot P-core và ngân sách ngoài 12 giây. Lấy một ca từ mỗi stratum của census bằng thứ tự băm đã khóa. Nếu có incumbent 120 giây trong archive, chọn `min(U, L+1)`. Các ca chưa có incumbent dùng `ceil(U/2)`. Bài đo dựa vào đúng binary và bộ kiểm định tham chiếu đã pin. Cả 60 lượt thoát sạch và trả đầu ra hợp lệ. Các đầu ra rỗng có `n=0` và được ghi là chưa đạt quota.

| Góc đầu vào | Engine yêu cầu | Đạt quota | Tổng bộ | Trung vị thời gian đến gain (giây) |
|---|---|---:|---:|---:|
| Cardinal | Auto | 10/10 | 117 | 4,427 |
| Liên tục | Auto | 10/10 | 117 | 5,159 |
| Cardinal | Tree search | 6/10 | 59 | 6,353 |
| Liên tục | Tree search | 3/10 | 19 | 6,893 |
| Cardinal | Direct trigonometry | 10/10 | 117 | 4,059 |
| Liên tục | Direct trigonometry | 10/10 | 117 | 4,520 |

Thời gian đến gain tính trên các lượt đạt quota trong từng arm. Bốn arm đạt 10/10 có cùng bộ case với nghiệm dương, nên có thể so thời gian trong phạm vi mẫu. Hai arm tree có số lượt đạt quota khác. Kiểm tra certificate cho thấy tree cardinal có hai certificate bị từ chối trước verifier, một lượt verifier không nhận chứng cứ và một bố cục bị verifier bác. Tree liên tục có ba certificate bị từ chối trước verifier, hai lượt verifier không nhận chứng cứ, một bố cục bị bác và một native timeout.

Miền liên tục ở đây là miền input `[0, 360]`. Mỗi engine vẫn dùng cơ chế lấy hoặc sinh số hữu hạn góc nội bộ. Kết quả dùng để chọn `cardinal + direct` vào phép thử anytime, cùng các yếu tố điều phối và đối chứng v0.6.

## A1.3 · Cơ chế thời gian và target

Mỗi cờ độc lập thay đổi một phần chính sách. Hạn theo đồng hồ đơn điệu, exact-quota, dọn Job Object, SHA-256 của byte và kiểm định ngoài được giữ trong cả đường đo.

| Cờ | Thay đổi |
|---|---|
| `--adaptive-verifier-reserve` | Dự phòng theo exposure của verifier gần đây. Coi timeout là quan sát cắt phải và giữ cửa sổ native tối thiểu. |
| `--adaptive-orthogonal-duration` | Chọn độ dài cardinal theo số lượng và độ phức tạp của chi tiết tại quota đã yêu cầu. |
| `--near-bound` | Thử quota kế tiếp khi đã ở gần cận thay vì nhảy xa. |
| `--stagnation` | Tăng thời gian cho quota liền kề bị kẹt và hạn chế bước nhảy sau khi hồi phục. |
| `--cardinal-escalation` | Thử thêm một lượt cardinal có kiểm soát nếu còn đủ ngân sách cho full-angle. |
| `--geometry-informed` | Chuyển sang full-angle khi kiểm tra span loại mọi góc cardinal cho ít nhất một polygon. Đây là tín hiệu chọn engine, không cắt target. |

Phiên matched 30 giây dùng 12 ca chẩn đoán, một arm mỗi cờ, `cardinal + direct` và `bound + orthogonal` từ checkout v0.6 đã khóa. Vòng 120 và 300 giây khởi chạy độc lập với arm tối ưu WA và đối chứng. Tín hiệu 30 giây có vai trò lựa chọn, hai ngân sách dài cung cấp quỹ đạo riêng cho cùng ca, seed và profile. Kết quả được ghi vào `EXPERIMENT_LEDGER` sau khi từng pha đóng.

| Arm 30 giây | Số bộ | WA (m²) |
|---|---:|---:|
| v0.6 `bound + orthogonal` | 167 | 50,653073 |
| `cardinal + direct` | 221 | 31,989472 |
| Adaptive verifier reserve | 173 | 47,933890 |
| Adaptive orthogonal duration | 166 | 49,783802 |
| Near-bound | 173 | 47,876403 |
| Stagnation | 172 | 49,400354 |
| Cardinal escalation | 167 | 49,796728 |
| Geometry-informed | 164 | 49,605816 |

Cả 96 lượt hợp lệ theo R0.7. Recipe `cardinal + direct` có WA thấp hơn v0.6 ở cả 12 block, với tổng WA thấp hơn 36,85%. Recipe này vừa cố định engine, miền góc và lịch allowance lâu hơn cardinal 2,6 giây. Phép so với v0.6 đo hiệu quả của cả recipe. Phép đo anytime factorial ghép các arm có cùng target schedule và allowance để tách ảnh hưởng góc và engine.

Reserve thích nghi thay đổi thực tế ở 148 hành động có receipt. Near-bound dùng quota liền kề thêm ở bốn dispatch. Trace của ca đã chọn chưa kích hoạt tuyến `polygon_cardinal_wall_miss` hay retry `cardinal_retry`. Dao động score ở các arm đó chưa phải bằng chứng về hai nhánh chưa kích hoạt. Đường chuyển engine theo geometry cần một ca có span loại cardinal để đo trong A1.2.
