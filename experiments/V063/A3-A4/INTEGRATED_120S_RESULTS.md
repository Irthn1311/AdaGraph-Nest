# Kết quả tích hợp fresh 120 giây

C3 đóng 256 lượt trên 32 input development và hai seed `306331`, `306333`. Mọi arm trong một block input–seed dùng cùng P-core và cùng oracle ngoài. Outer budget là 120 giây, solver nhận 118,75 giây, memory cap 768 MiB mỗi Job. Commit đo là `56f5003aed9a6f686a9e673b62e2e3ef56b28a8c`. C3 nối lại từ SQLite bằng cùng manifest và giữ nguyên điểm các lượt đã kết thúc. [Registry](CASE_REGISTRY.json) · [Cấu hình và lịch đo](EXPERIMENT_LEDGER/benchmark-recipes.json)

| Arm | Bộ | WA m² | Hợp lệ | Thắng/hòa/thua trước A1 |
|---|---:|---:|---:|---:|
| Cardinal-Direct A1 | 988 | 181.250862 | 63/64 | — |
| Parent hybrid-fit | 1.181 | 129.347847 | 63/64 | 30/33/1 |
| Warm hybrid | 1.190 | 123.897037 | 64/64 | 29/34/1 |
| Hybrid warm-angle | **1.191** | **122.864795** | **64/64** | **29/35/0** |

Hybrid warm-angle giảm WA **58,386067 m² (32,21%)** và tăng **203 bộ** trước A1 khi tính cả điểm phạt. Cấu hình này cải thiện 21/32 input ở ít nhất một seed, trong đó 8 input cải thiện ở cả hai seed. Hai challenger warm đều có 64/64 đầu ra qua oracle Python.

| Seed | Cardinal-Direct A1 | Parent hybrid-fit | Warm hybrid | Hybrid warm-angle |
|---|---:|---:|---:|---:|
| 306331 | 522 / 84.039900 | 599 / 60.188037 | 598 / 60.669231 | 598 / 60.435449 |
| 306333 | 466 / 97.210962 | 582 / 69.159810 | 592 / 63.227807 | 593 / 62.429346 |

Mỗi ô ghi bộ và WA m². Hybrid warm-angle cải thiện trước A1 ở cả hai seed. Parent hybrid-fit có WA thấp nhất ở seed `306331`.

## Ảnh hưởng của hai lượt lỗi

`set_000495.json` của parent hybrid-fit trả mã 2 sau khi Job admission chưa xác nhận dọn xong. `set_000700.json` của A1 hết deadline mà Job ngoài chưa xác nhận drain. Cả hai ở seed `306333` và mỗi lượt chịu phạt 9 m². Sáu attempt bị gián đoạn được ghi riêng rồi tiếp tục ở cùng run identity. [Sổ sự cố](FAILURE_MODE_REGISTER.md)

Phép kiểm độ nhạy lấy đúng 62 block mà cả bốn arm đều hợp lệ. Trong phần này A1 đạt 976 bộ, WA 170,251768 m². Hybrid warm-angle đạt 1.152 bộ, WA 118,812973 m², giảm **30,21%**. Parent hybrid-fit đạt 1.154 bộ và 118,295119 m², thấp hơn hybrid warm-angle 0,517854 m². Phép kiểm này giải thích ảnh hưởng của cleanup tới thứ tự hai challenger. Bảng điểm chính vẫn giữ đủ 64 block.

## Điểm tăng đến từ đâu

| Arm | Action gain đã xác minh | Gain từ Direct | Gain từ operator khác | Trung vị từ gain cuối đến lúc trả |
|---|---:|---:|---|---:|
| Cardinal-Direct A1 | 377 | 988 bộ | 0 | 54,842 s |
| Parent hybrid-fit | 336 | 1.181 bộ | 0 | 91,224 s |
| Warm hybrid | 337 | 1.189 bộ | 1 bộ từ persistent | 93,714 s |
| Hybrid warm-angle | 338 | 1.190 bộ | 1 bộ từ mở góc | 92,867 s |

Bảng gain dùng các trace ghép được với điểm hợp lệ cuối lượt. Warm hybrid tăng từ persistent một lần trong 181 action trên `set_000147.json`, seed `306331`. Hybrid warm-angle tăng một lần trong 43 action mở góc trên `set_000232.json`, seed `306331`. Action đó chuyển sang full-range và nâng 11 lên 12 bộ trong 15,939 giây. 74 lần persistent và 63 lần blocker của arm này giữ nguyên quota. Gain tốt hơn đến sớm hơn, sau đó khoảng thời gian cuối lượt giữ nguyên incumbent dài hơn A1. Thử nghiệm ghép cặp ở C2 xác định lợi ích của admission khi giữ cùng coordinator. C4 kiểm thêm parent hybrid và parent hybrid-fit trên một P-core.

Trong các lượt hợp lệ, trung vị gap tới cận chứng nhận là 4 bộ cho mỗi arm. Gap lớn nhất giảm từ 23 bộ ở A1 xuống 8 bộ ở mỗi challenger. Cả bốn arm có 0 lượt chạm cận chứng nhận.

Trung vị time-to-best của hybrid warm-angle là 25,042 giây, so với 63,178 giây của A1. Trung vị wall cả lượt của hai arm lần lượt là 117,811 và 117,828 giây. Chiến dịch giữ cùng ngân sách ngoài để tìm kiếm tiếp sau khi có nghiệm đầu. [Đường cong incumbent](EXPERIMENT_LEDGER/gain-curves.png)

Kết quả áp dụng cho panel development 32 input, gồm 16 ca ngoài các panel A1-long và A2 B2 đã index. [Kết quả theo nhóm hình học](PERFORMANCE_LANDSCAPE_UPDATE.md) · [Điểm từng lượt](EXPERIMENT_LEDGER/results.csv)
