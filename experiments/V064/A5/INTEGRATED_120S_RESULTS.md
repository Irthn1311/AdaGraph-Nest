# D3 · Fresh 120 giây

32 input development, hai seed 406431 và 406433. Sáu P-core, mỗi Job một luồng, cap 768 MiB. **320/320 lượt hợp lệ**, tất cả đạt deadline và được xác nhận cleanup ở solver lẫn recheck. Toàn bộ 64 block thuộc tập common-valid. [Điểm từng lượt](EXPERIMENT_LEDGER/d3-results.csv)

| Arm | Bộ | WA m² | Thắng–hòa–thua trước Parent | First / best gain median (s) |
|---|---:|---:|---:|---:|
| Parent hybrid-fit | 1207 | 120,922323 | đối chứng | 0,818 / 16,761 |
| Direct reliable (P0) | 1206 | 121,169735 | 0–63–1 | 0,818 / 14,758 |
| Portfolio stagnation (P3) | 1203 | 122,035885 | 0–60–4 | 0,845 / 12,687 |
| Hybrid warm-angle | 1202 | 122,956879 | 0–59–5 | 0,813 / 15,304 |
| Team improved | 1157 | 140,345405 | 1–21–42 | 5,572 / 114,457 |

P0 kém Parent đúng một bộ và 0,247412 m² WA. P3 kém P0 ba bộ, với 0 thắng, 61 hòa và 3 thua. Toàn bộ 1.203 bộ của P3 đến từ 727 action Direct. 87 action Team và bốn action mở góc không tăng quota. Team improved thắng Parent một block trên `set_000095.json`, seed 406433. Chưa có nhóm hình học nào thắng ổn định qua hai seed.

| Arm | Seed 406431 · bộ / WA m² | Seed 406433 · bộ / WA m² |
|---|---:|---:|
| Parent hybrid-fit | 604 / 60,253312 | 603 / 60,669011 |
| Direct reliable (P0) | 604 / 60,253312 | 602 / 60,916423 |
| Portfolio stagnation (P3) | 603 / 60,602001 | 600 / 61,433884 |
| Hybrid warm-angle | 601 / 61,427801 | 601 / 61,529078 |
| Team improved | 578 / 70,507430 | 579 / 69,837975 |

Median wall lần lượt là 117,742 s ở Parent, 114,355 s ở P0, 114,311 s ở P3, 117,757 s ở Hybrid warm-angle và 114,840 s ở Team improved. Đây là phép đo throughput. Một số probe E-core chạy riêng trong thời gian D3. Kết luận timing có kiểm soát cần replay D4.

Certified gap trung vị là bốn bộ ở cả năm arm. Không lượt nào chạm cận. Median từ lần admit tốt nhất đến lúc thoát Job là 101,007 giây với Parent và 99,399 giây với P0. Team improved có median tương ứng 0,027 giây vì bố cục thường được admit sát cuối lượt. Chỉ số ở tầng admission này không đo thời gian plateau bên trong kernel Team. [Đồng hồ trong kernel](team-native-profile/README.md)
