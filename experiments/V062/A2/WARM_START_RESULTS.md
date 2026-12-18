# A2.2 · Movable warm start

A2 build executable riêng dùng PackingSolver library tại `43062ab1acda30b605fb406e0318a6a2eee1dbb0` trên Windows. Python dựng và ràng buộc canonical problem, quota, thứ tự type, frame và chính sách góc. C++ tạo `Instance` theo target, dựng seed cùng object và cho separator điều chỉnh pose. Các hành động bị giới hạn bằng Job Object và guard chi phí cặp. Nghiệm đủ quota được serialize và qua verifier tham chiếu trước khi dùng làm incumbent.

## Thí nghiệm conditioned

Hai fixture và bốn input development từ factorial 12 giây. Mỗi arm nhận cùng source layout đã kiểm định trước, cung cấp cùng miền góc. Arm cold bỏ qua pose khởi tạo. Full nhập toàn bộ; selective giữ một tập con; perturbed dịch/đổi bố cục ban đầu theo seed; destroy bỏ một phần pose rồi native khởi tạo lại chỗ trống. Đây là nhập seed có thể di chuyển, khác với khóa tọa độ.

| Khởi tạo | Development đạt target | Pose yêu cầu | Pose nhập còn đúng khi kết thúc khởi tạo | Trung vị khởi tạo (ms) | Trung vị từ dispatch đến verify (s) |
|---|---:|---:|---:|---:|---:|
| Cold | 8/8 | 0 | 0 | 240,6 | 6,682 |
| Full | 8/8 | 1.270 | 1.254 | 44,2 | 6,198 |
| Selective | 8/8 | 636 | 630 | 171,9 | 6,028 |
| Perturbed | 8/8 | 1.270 | 251 | 43,8 | 5,143 |
| Destroy | 8/8 | 952 | 940 | 106,9 | 6,311 |

Cả 20 lượt biến thể fixture đạt target. Các arm cùng đạt quota nên khác biệt thời gian mô tả chi phí và tính chất seed trên mẫu, với chi phí tạo nguồn đã tách riêng. Arm perturbed giữ nguyên đúng một pose gốc qua khởi tạo trên các lượt development. Không dùng kết quả conditioned để kết luận chất lượng 120 giây. [PoC A1](../../V061/A0-A1/WARM_START_FEASIBILITY.md)

## Chèn trước từ hai incumbent cùng quota

Hai bố cục `set_000855.json` đã được xác minh độc lập ở 5 bộ, từ Packing v0.6 và quota ladder v0.5. Cả hai thử cùng quota 6, seed, thời lượng native và E-core. Thiết kế ban đầu cho phép đủ quota ở một type, trái contract partial seed của executable. Hai arm chèn thất bại ở cả hai block. Sau khi để native ít nhất một slot trống cho từng type, cả sáu lượt đều được xác minh tại quota 6.

| Variant | Đạt quota | Số pose chèn trước, theo hai nguồn | Pose gốc còn ở kết quả cuối | Wall đến verifier (s), theo hai nguồn |
|---|---:|---|---|---|
| Full | 2/2 | 0 · 0 | 140 · 142 | 4,348 · 4,376 |
| Random insertion | 2/2 | 18 · 18 | 135 · 123 | 3,979 · 3,793 |
| Chèn theo hộp bao | 2/2 | 7 · 6 | 41 · 41 | 4,368 · 6,459 |

Cùng một input ở hai trạng thái nguồn. Kết quả có thể chỉ ra xử lý nội bộ đã thay nhiều pose dù bố cục đầu có vẻ khả quan theo hộp bao. Mẫu này chưa đủ để chọn một cơ chế chèn dựa trên thời gian.

## Đo toàn hành trình

Các arm anytime tự tạo nghiệm đầu, tính chuyển đổi và kiểm định trong cùng ngân sách 120 giây. Warm và cold đều có thể lấy miền góc từ nghiệm ngay trước; chỉ warm nhập các pose được chọn. Miền góc có thể thay đổi khi hai arm đạt incumbent khác nhau. Bốn case dùng chung E-core mask giữa các arm của từng block, seed 206217.

| Arm | Valid | Tổng bộ | WA (m²) | Thắng/hòa/thua so với cold native |
|---|---:|---:|---:|---|
| Cardinal-Direct A1 | 4/4 | 100 | 11,387587 | 2/2/0 |
| Cold native | 4/4 | 96 | 12,268618 | — |
| Full movable | 3/4 | 82 | 15,742297 | 1/0/3 |
| Selective | 4/4 | 103 | 10,738854 | 2/2/0 |
| Destroy | 4/4 | 103 | 10,738854 | 2/2/0 |
| Full movable · restart | 4/4 | 103 | 10,839984 | 2/0/2 |
| Full movable · persistent | 4/4 | 104 | 10,575330 | 2/1/1 |

Persistent có tổng WA thấp nhất trên bốn ca này. Full movable một slice thua cold khi tính cả lượt exit 2. Trong lượt đó solver đã ghi incumbent 10 bộ lên stdout nhưng khâu dọn verifier con chưa được xác nhận kịp hạn, nên bảng giữ điểm phạt toàn tấm. Trung vị dựng lại pose cho mọi arm native nằm trong khoảng 0,954–1,032 giây mỗi action có source. So sánh chất lượng có phạm vi bốn input trên profile E-core. [Sổ thực nghiệm](EXPERIMENT_LEDGER/README.md)
