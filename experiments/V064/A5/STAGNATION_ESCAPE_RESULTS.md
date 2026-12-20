# D1 · Can thiệp ở cùng incumbent

D1 lấy 15 input development và hai seed 406411/406413. Mỗi block cung cấp cùng witness đã xác minh, cùng quota đích `k+1` và cùng lease 18 giây cho một action trong outer Job 24 giây. Nghiệm nguồn được bind bằng token và hash tự động. Mỗi terminal output qua verifier Python độc lập. Cả **330/330 lượt hợp lệ**. Thành công ở bảng dưới là admit được đúng `k+1`.

| Action | Gain / 30 block | Chỉ arm / chỉ direct |
|---|---:|---:|
| Cardinal-Direct | 10 | đối chứng |
| Widen | 10 | 0 / 0 |
| Packing native cold | 10 | 0 / 0 |
| Packing full movable | 10 | 0 / 0 |
| Packing selective | 10 | 0 / 0 |
| Packing destroy-and-repair | 10 | 0 / 0 |
| Packing persistent | 10 | 0 / 0 |
| Team cold | 6 | 0 / 4 |
| Team warm | 10 | 0 / 0 |
| D4 | 0 | 0 / 10 |
| A5 quota frontier | 2 | 0 / 8 |

Team warm thắng Team cold ở bốn block, gồm cả hai seed trên `set_000205.json` và `set_000326.json`. Hai arm cùng giữ code native, target và allowance. Direct cũng tăng được đúng một bộ ở cả bốn block đó. Native cold và các biến thể warm Packing có cùng tập block tăng quota. Frontier A5 thành công ở hai seed trên `set_000592.json`; direct cũng thành công ở đó.

Nhóm 20 block mà direct đình trệ vẫn chưa có gain từ các action đã thử. Đó là giới hạn của các recipe, seed, witness và allowance đã khóa. Tập tiếp theo nên phân biệt vùng hình học khó với thời gian native hoặc verifier, rồi thử can thiệp cùng allowance trên các plateau chưa giải được. [Geometry operators](GEOMETRY_OPERATOR_RESULTS.md) · [Chuyển trạng thái](CROSS_SOLVER_STATE_TRANSFER.md)

## Probe E19 · Team-native `fits`

Thử mode `fits` của kernel v4 trên ba witness đã khóa, cùng hai seed và outer 24 giây. Mode này dùng điểm di chuyển theo fit và kích hoạt perturbation khi local search đình trệ. Hai arm dùng cùng binary, warm source, lease và oracle. Cả **12/12** lượt hợp lệ. `legacy` tăng quota ở hai seed của `set_000326.json`, còn `fits` giữ quota nguồn. Trên `set_000130.json` và `set_000495.json` cả hai giữ quota nguồn. `fits` thua hai và hòa bốn block, chênh lệch tổng WA **+0,416437 m²**.

Panel nhỏ chạy nối tiếp trên E19 trong lúc D3 dùng sáu P-core. Nó đánh giá recipe ở cùng affinity và không nhập vào bảng D3. Giữ `legacy` trong cấu hình đã khóa. [Kết quả probe](EXPERIMENT_LEDGER/team-move-diagnostic.csv) · [Lệnh chạy](../../../scripts/r07/v064_team_move_diagnostic.py)
