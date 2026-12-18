# Sổ thí nghiệm ADA-DO-01

Thư mục công bố phục vụ đọc lại phép đo. Bản cục bộ giữ manifest, SQLite, JSONL theo lượt, native receipt, byte đầu ra và token độc lập. Các digest trong bảng tổng hợp liên kết trở lại sổ cục bộ. `SHA256SUMS.txt` của chiến dịch ghi hash các tệp công bố.

| Pha | Vai trò | Cách ghép cặp |
|---|---|---|
| `factorial12` | Tách factor engine và miền góc, fixed target | Mười ca development thuộc mười stratum. Cùng quota, seed, ngân sách ngoài 12 s và slot CPU trong mỗi block. |
| `ablation30` | Chọn một challenger cho horizon dài | 12 ca chẩn đoán, mỗi cơ chế opt-in riêng so với Packing v0.6 đã pin. Ngân sách ngoài 30 s. |
| `horizon120` | Chạy mới với deadline 120 s | Cùng 12 ca, một challenger khóa từ ablation và đối chứng. Không lấy kết quả từ prefix của run dài. |
| `horizon300` | Thăm dò headroom dài hạn | Ghép đúng arm, seed và profile với horizon120. Tăng deadline lên 300 s. Mọi kết quả của pha này thuộc nghiên cứu. |

Mỗi cây tiến trình dùng một slot trong sáu P-core, giữ cố định trong block. Các pha lâu có thời gian thực tế khác nhau theo điểm dừng và chờ verifier. Cộng các thời điểm báo cáo chỉ khi chúng có cùng gốc thời gian và phạm vi. Những con số trong các pha chỉ dùng verifier R0.7 tham chiếu.

Định danh riêng của official input, dữ liệu hình học, layout và certificate thô nằm ở archive cục bộ. Các file `*.json` trong sổ công bố chỉ chứa tổng hợp theo arm, stratum hoặc alias và hash đã rà soát.
