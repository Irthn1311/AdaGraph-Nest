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

Hai lần tăng của mỗi arm có gain đều ở `set_000855.json`, từ 5 lên 6 kit với seed `306311` và `306313`. Một panel diagnostic riêng dùng token nguồn đã được kiểm định trong archive để giữ đủ lease action trên những block thiếu dispatch. Proposal mới vẫn qua verifier trong deadline. [Warm](WARM_SEARCH_EXPANSION.md) · [Giới hạn repair](LNS_AND_BLOCKER_REPAIR.md)

### Panel nguồn sớm · một E-core

Lấy bố cục dương từ lượt C0 12 giây của Cardinal-Direct cho `set_000326`, `set_000592`, `set_000755` và `set_000855`. Mỗi arm có hai seed, cùng deadline và cùng quota đích. 48/48 lượt dispatch và đều qua external recheck. Continue direct, cold, persistent và blockers đạt 8/8 đích. D6 đạt 2/8, đều ở `set_000755.json`. D4 đạt 0/8. Panel này bổ sung can thiệp ở nguồn còn khoảng trống và giữ riêng lớp CPU với panel P-core.

## Panel thành phần kế tiếp

C2 component cố định cùng 20 ca với phép so admission. So parent hybrid với hybrid-fit để cô lập fit/wall. So tiếp các ngưỡng warm và blocker, warm có verifier tăng tốc, graph repair, toàn tổ hợp và arm `team-native` từ nhánh thành viên. Mỗi pha tổng hợp từ ledger đóng riêng. C3 dùng lượt fresh ở 120 giây để kiểm tra khả năng giữ lợi thế.
