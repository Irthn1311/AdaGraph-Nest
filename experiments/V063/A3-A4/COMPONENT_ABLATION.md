# Ablation thành phần

## Admission · C2, 20 input và một seed

| Vị trí admission | Reference | Hybrid | So với đối chứng cùng vị trí |
|---|---:|---:|---|
| Adapter | 351 bộ, 45.028836 m² | 368 bộ, 39.782944 m² | 9 thắng, 11 hòa |
| Parent | 351 bộ, 45.028836 m² | 368 bộ, 39.782944 m² | 9 thắng, 11 hòa |

Cardinal-Direct A1 đóng băng cũng đạt 351 bộ và 45,028836 m². Hai đường hybrid có cùng kết quả trên toàn panel. Mỗi ca và seed là một block cùng P-core. CPU và wall của tiến trình verifier được phân tích riêng khỏi score. [Chi tiết lượt gọi và tail](NATIVE_VERIFIER_INTEGRATION.md) · [Kết quả ghép cặp](EXPERIMENT_LEDGER/matched-summary.json)

## Conditioned · C1

Mọi arm dùng cùng nguồn đã kiểm tra, đích `k+1` và action 16 giây. `direct` là tiếp tục dùng Cardinal-Direct ở đích đó. So native cold với warm trên cùng binary và domain nguồn, restart với persistent cùng số slice, D4/D5/D6 với hồi đáp import và oracle độc lập. C1 đóng điểm ở deadline ngoài 24 giây và không cập nhật BKS từ các chứng cứ được cấp bố cục trước.

### Panel nguồn sát plateau

390/390 output qua external recheck. C1 xác minh lại witness trong ngân sách ngoài ở từng lượt. 137 lượt giữ source vì thời gian còn lại sau bước này không đủ cấp trọn lease 16 giây. Chỉ 253 lượt đã dispatch. Năm input không chạy được action ở bất kỳ arm nào là `set_000036`, `set_000205`, `set_000326`, `set_000409` và `set_000755`.

| Operator | Action đã chạy | Đạt `k+1` |
|---|---:|---:|
| Continue direct | 19 | 2 |
| Native cold | 20 | 2 |
| Warm full / destroy / blockers | 20 mỗi arm | 2 mỗi arm |
| Warm selective / perturbed / restart | 19 mỗi arm | 2 mỗi arm |
| Warm persistent | 20 | 2 |
| D4 | 20 | 0 |
| D5 | 18 | 0 |
| D6 | 19 | 2 |
| Widen | 20 | 2 |

Hai lần tăng của mỗi arm có gain đều ở `set_000855.json`, từ 5 lên 6 kit với seed `306311` và `306313`. [Warm](WARM_SEARCH_EXPANSION.md) · [Giới hạn repair](LNS_AND_BLOCKER_REPAIR.md)

### Panel nguồn sát plateau dùng token archive · hai E-core

Tám input và hai seed cho mỗi arm. Harness ràng buộc token archive với đúng byte và bài toán của nguồn, rồi dành đủ lease 16 giây cho từng action. Proposal mới tiếp tục qua admission trong deadline. Cả 208 lượt đều dispatch và có output qua oracle ngoài.

| Arm | Action đã chạy | Đạt `k+1` | Kết quả còn lại |
|---|---:|---:|---|
| Continue direct | 16 | 2 | 13 certificate bị từ chối, 1 timeout admission |
| Native cold | 16 | 2 | 13 lượt thiếu proposal, 1 timeout admission |
| Warm full, selective, perturbed, destroy, blockers | 16 mỗi arm | 2 mỗi arm | 14 timeout native mỗi arm |
| Warm persistent | 16 | 2 | 13 lượt thiếu proposal, 1 timeout native |
| Warm restart | 16 | 2 | 14 lượt thiếu proposal |
| D4 | 16 | 0 | 13 search miss, 3 timeout |
| D5 | 16 | 0 | 12 search miss, 4 timeout |
| D6 | 16 | 0 | 16 timeout |
| Widen | 16 | 0 | 14 certificate bị từ chối, 2 timeout admission |

Hai lần tăng của direct, cold và mỗi biến thể warm đều ở `set_000755.json`, từ 27 lên 28 bộ. Panel này đo hành động có điều kiện trên source đã có. Các dòng nguồn archive được giữ riêng với phép thử P-core có tính chi phí recheck nguồn. [Điểm theo từng lượt](EXPERIMENT_LEDGER/results.csv)

### Panel nguồn sớm · một E-core

Lấy bố cục dương từ lượt C0 12 giây của Cardinal-Direct cho `set_000326`, `set_000592`, `set_000755` và `set_000855`. Mỗi arm có hai seed, cùng deadline và cùng quota đích. 48/48 lượt dispatch và đều qua external recheck. Continue direct, cold, persistent và blockers đạt 8/8 đích. D6 đạt 2/8, đều ở `set_000755.json`. D4 đạt 0/8. Panel này bổ sung can thiệp ở nguồn còn khoảng trống và giữ riêng lớp CPU với panel P-core.

## C2 component · cùng 20 ca ở 30 giây

| Arm | Bộ | WA m² | Thắng/hòa/thua trước A1 |
|---|---:|---:|---:|
| Cardinal-Direct A1 | 351 | 45.028836 | — |
| Parent reference | 349 | 45.657680 | 0/19/1 |
| Parent hybrid | 368 | 39.782944 | 9/11/0 |
| Parent hybrid-fit | 369 | 39.140747 | 10/10/0 |
| Warm continuation | 344 | 47.151458 | 0/15/5 |
| Warm early, warm stagnation, warm blockers | 351 mỗi arm | 45.028836 mỗi arm | 0/20/0 mỗi arm |
| Warm hybrid | 369 | 39.140747 | 10/10/0 |
| Repair stagnation | 351 | 44.916179 | 1/18/1 |
| Hybrid composition | 369 | 39.140747 | 10/10/0 |
| Team native | 349 | 46.273495 | 2/11/7 |

Cả 240 lượt qua kiểm định độc lập. Parent hybrid-fit có 160 action Cardinal-Direct và 100 action tăng quota. Hai arm kết hợp mỗi arm có 5 lần gọi persistent. Mọi lần tăng quota của hai arm đều đến từ Cardinal-Direct. Vì vậy, phép so cùng coordinator quy được lợi thế 30 giây cho đường admission. Thời gian từ gain cuối đến khi trả output của parent hybrid-fit có trung vị 17,56 giây, so với 12,11 giây của A1. Warm continuation gọi 124 action persistent, đạt 70 gain từ các action này và kết thúc với ít hơn A1 bảy kit.

Trong C3, cụm warm và mở góc giữ lại các operator có cơ sở thử ở budget dài. Kết quả D4/D5 trên C1 dẫn tới một tổ hợp bỏ bước graph trong C3. Graph còn arm độc lập đã có receipt. `team-native` được đưa vào controlled replay ở một ca thắng C2 để kiểm tra khả năng giữ lợi thế khi có 120 giây. [Điểm từng lượt](EXPERIMENT_LEDGER/results.csv) · [A3–A4](REPORT_VI.md)

Trong C3, mỗi arm warm chỉ có một bộ tăng từ action ngoài Cardinal-Direct. Parent hybrid-fit thu hẹp chênh lệch trên 62 block đồng hợp lệ và hai lỗi Job ảnh hưởng thứ tự theo WA toàn panel. [Kết quả C3 và kiểm độ nhạy](INTEGRATED_120S_RESULTS.md)
