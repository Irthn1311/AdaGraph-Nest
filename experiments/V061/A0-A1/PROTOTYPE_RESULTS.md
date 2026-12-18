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

Phiên matched 30 giây dùng 12 ca chẩn đoán, một arm mỗi cờ, `cardinal + direct` và `bound + orthogonal` từ checkout v0.6 đã khóa. Vòng 120 và 300 giây khởi chạy độc lập với arm tối ưu WA và hai đối chứng. Tín hiệu 30 giây có vai trò lựa chọn, hai ngân sách dài cung cấp quỹ đạo riêng cho cùng ca, seed và profile.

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

Adaptive orthogonal duration cấp quá 2,6 giây trong 46 hành động. Trong arm stagnation, trace chưa có chuyển sang auto ngay sau hai lần miss liên tiếp. Mức độ kích hoạt giới hạn phạm vi diễn giải của từng phép ablation.

## Horizon 120 và 300 giây

| Ngân sách | Arm | Valid | Bộ | Tổng WA (m²) | Trung vị first gain (s) | Trung vị best gain (s) |
|---:|---|---:|---:|---:|---:|---:|
| 120 | v0.6 `bound + orthogonal` | 12/12 | 214 | 35,366982 | 1,845 | 86,951 |
| 120 | v0.5 quota ladder | 12/12 | 217 | 34,174606 | 1,501 | 99,151 |
| 120 | `cardinal + direct` | 12/12 | 246 | 24,672231 | 1,228 | 54,753 |
| 300 | v0.6 `bound + orthogonal` | 12/12 | 231 | 31,294109 | 1,787 | 101,627 |
| 300 | v0.5 quota ladder | 12/12 | 242 | 28,028157 | 1,525 | 131,577 |
| 300 | `cardinal + direct` | 12/12 | 254 | 22,263272 | 1,243 | 58,591 |

Các vòng này dùng 12 ca đã dùng chọn challenger ở 30 giây. Ở 120 giây, challenger thắng/hòa/thua 10/2/0 so với v0.6 và 9/3/0 so với ladder. Ở 300 giây, hai tỷ lệ là 8/4/0 và 7/5/0. Trung vị bộ nhớ đỉnh cây tiến trình được lấy mẫu ở 120 giây là 92,7 MiB với challenger, 223,9 MiB với v0.6 và 95,7 MiB với ladder. Ladder chạy ở đợt riêng dưới cùng CPU mask từng cặp. Số liệu thời gian giữa hai đợt dùng mô tả. Kết quả 300 giây chỉ phục vụ nghiên cứu. [Ledger 120 giây](EXPERIMENT_LEDGER/horizon120.json) · [Ledger 300 giây](EXPERIMENT_LEDGER/horizon300.json)

Trong trace 300 giây, challenger đạt 250 bộ tại giây 120, 252 tại giây 180 và 254 ở cuối lượt. Run 120 giây độc lập đạt 246 bộ. Trung vị quãng cuối không tăng incumbent trong run 300 giây là 239 giây. Hai ca challenger còn tăng sau giây 180 và gain muộn nhất tới ở giây 201,47. A0–A1 dừng ở 300 giây. Với vẫn còn headroom, một phép so can thiệp repair hoặc seed có giá trị chẩn đoán cao hơn việc kéo cùng recipe lên 900 giây. [Đường cong và headroom](EXPERIMENT_LEDGER/headroom.json)

## Factorial anytime 30 giây

| Engine | Góc | Bộ | Tổng WA (m²) |
|---|---|---:|---:|
| Direct | Cardinal | 221 | 31,989472 |
| Auto | Cardinal | 212 | 34,779480 |
| Direct | Theo hình học, rời rạc | 198 | 39,351099 |
| Direct | Liên tục | 196 | 38,838240 |
| Auto | Liên tục | 185 | 43,546545 |

Chạy 48 lượt mới và tái sử dụng 12 lượt `cardinal-direct` từ ablation theo đúng case, seed, lịch quota, allowance, giới hạn ngoài và CPU mask. 60/60 đầu ra hợp lệ. Giữ engine direct và đổi từ liên tục sang cardinal cho 8 thắng, 4 hòa, 0 thua. Giữ cardinal và đổi auto sang direct cho 4 thắng, 7 hòa, 1 thua. Góc rời rạc theo hình học thắng direct liên tục 3, hòa 6 và thua 3. Miền góc rộng có thể cần thiết cho ca span đặc biệt. Kết quả ủng hộ cardinal-direct làm ứng viên đi tiếp và giữ full-angle làm nhánh cần thử riêng trên ca phù hợp. [Ledger factorial anytime](EXPERIMENT_LEDGER/anytime-factorial30.json)
