# Opportunity audit A5

Đối chiếu **3.955 action** từ năm pha đã đóng của A3–A4. Script `scripts/r07/v064_audit.py` đọc bản ghi terminal, trace dispatch và gain, receipt native và verifier còn nguyên. Khi receipt xác nhận candidate nhưng hết lease, bản ghi vẫn giữ gain bằng không. Các nhãn như `geometry_or_quota_invalid` được giữ chung nếu log cũ thiếu diagnostic để tách nguyên nhân. [Bảng tổng hợp](EXPERIMENT_LEDGER/opportunity-aggregate.json)

| Arm C3 | Operator | Action | Action tăng quota | Bộ đóng góp | Tín hiệu |
|---|---|---:|---:|---:|---|
| Cardinal-Direct A1 | Direct | 919 | 377 | 988 | 264 lần thiếu certificate, 259 lần verifier timeout |
| Parent hybrid-fit | Direct | 865 | 336 | 1181 | 465 lần thiếu certificate, 51 native timeout, một cleanup chưa xác nhận |
| Hybrid warm-angle | Direct | 699 | 337 | 1190 | 320 lần thiếu certificate và 238 chữ ký thử lặp lại |
| Hybrid warm-angle | Persistent | 74 | 0 | 0 | 74 search miss |
| Hybrid warm-angle | Blocker | 63 | 0 | 0 | 55 native timeout |
| Hybrid warm-angle | Mở góc | 43 | 1 | 1 | Một gain đã admit, 38 lần thiếu certificate |
| Warm hybrid | Persistent | 181 | 1 | 1 | 178 search miss, hai native timeout |

Chữ ký lặp nhóm theo thông tin đã ghi về operator, trạng thái và target. Mỗi lần vẫn có thể dùng seed khác và thăm vùng tìm kiếm khác. Chênh lệch giữa incumbent, BKS và cận chứng nhận giúp chọn ca chẩn đoán. Điểm infeasibility cần chứng minh theo phạm vi hình học.

| Phát hiện | Can thiệp và đối chứng |
|---|---|
| Native tìm thấy bố cục lớn, admission hết giờ | Tách các cutoff và xác thực SHA tự động để bật đúng hybrid-fit. So D0 ban đầu với vòng qualification và đọc effective variant. |
| Search miss kéo dài sau quota cuối cùng | So direct trên cùng source và allowance với warm, team, mở góc và frontier repair ở D1. D2 và D3 tính cả thời gian tạo incumbent. |
| Pool repair thiếu ứng viên hoặc hết lease | Ghi theo loại mảnh, độ sâu frontier và mức thiếu quota. Đối chứng cùng scope có thể phân biệt import failure với search miss. |
| Có rủi ro mất toàn bộ điểm sau cleanup | Fault injection trên Job và replay `set_000495.json`, `set_000700.json` với seed gốc trong D4. |
| Portfolio có thể tiêu thời gian sau gain vào action ít giá trị | So P0 với P3–P5 trên cùng hợp đồng menu. Kiểm tổng WA kèm penalty, gain theo action và thời gian chiếm dụng. |

### Chọn ca

D1 dùng 15 input có source chứng kiến và hai seed ghép cặp. Các ca chủ đích gồm `set_000326.json` có tín hiệu từ hai họ solver, `set_000232.json` từng hưởng lợi từ mở góc, `set_000495.json` và `set_000700.json` có lỗi terminal lịch sử. Các ca còn lại bù độ phức tạp, kích thước bố cục và hiện tượng plateau. D2 phủ 10 strata trong 24 input. D3 dùng 32 input, trong đó 20 input ngoài D1/D2. Mỗi input vẫn được gắn exposure lịch sử riêng. [Case registry](CASE_REGISTRY.json)

Source của D1 đã qua verifier và được pin trong manifest private. Một số source lấy từ lượt nghiên cứu 300 giây hoặc từ layout lịch sử của solver khác. Phạm vi của chúng là so sánh cơ chế conditioned trên cùng source.
