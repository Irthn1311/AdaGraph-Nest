# D2 · Sàng lọc thành phần 30 giây

24 input development thuộc 10 strata, seed 406421. Cùng outer budget 30 giây, solver budget 28,75 giây, giới hạn 768 MiB, Job một luồng trên P-core và verifier ngoài Python R0.7. Cả **240/240 lượt hợp lệ**, toàn bộ 24 block thuộc tập common-valid. [Danh sách input](CASE_REGISTRY.json)

| Arm | Bộ | WA (m²) | Thắng–hòa–thua trước Parent |
|---|---:|---:|---:|
| Parent hybrid-fit | 500 | 47,221610 | đối chứng |
| Hybrid warm-angle | 500 | 47,221610 | 0–24–0 |
| Portfolio stagnation (P3) | 500 | 47,221610 | 0–24–0 |
| Portfolio geometry (P4) | 500 | 47,221610 | 0–24–0 |
| Direct reliable (P0) | 499 | 47,700662 | 0–23–1 |
| Portfolio adaptive (P5) | 492 | 50,064273 | 0–16–8 |
| Portfolio fixed (P2) | 476 | 53,215764 | 0–16–8 |
| Team improved | 477 | 54,549561 | 0–6–18 |
| Team-native v0.6.3 | 472 | 56,090274 | 0–4–20 |
| NestCore | 473 | 56,136213 | 0–5–19 |

Tổng WA cộng các giá trị rational từ ledger. Team improved giảm 1,540713 m² so với Team-native v0.6.3 và có thêm năm bộ. Hai arm khác đồng thời ở kernel, cách khởi động action và admission, vì vậy hiệu ứng đo được thuộc cấu hình tích hợp. NestCore bổ sung đường tìm kiếm độc lập và kết quả dương qua oracle. Screen này chưa xác lập lợi thế của NestCore trước các finalist.

Quy tắc chọn giữ hai anchor V063, Team tốt nhất, adaptive tốt nhất và P0 control chung menu. P3 và P4 hòa tổng điểm, thứ tự khai báo đã khóa chọn P3. P2 và NestCore ở lại panel D2. D3 chạy mới ở 120 giây trên 32 input và hai seed. D2 dùng trigger 9 giây và late guard 6 giây, còn panel 120 giây dùng 16 và 12 giây. [Quy tắc chọn](../../../scripts/r07/v064_run.py) · [Thiết kế policy](ADAPTIVE_PORTFOLIO_DESIGN.md)
