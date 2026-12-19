# Mở rộng mutable warm search

`WarmProposalSolver` nhận byte và token của incumbent hiện tại. Token phải ràng buộc đúng bài toán, đúng layout và quota dương thấp hơn đích. Adapter lưu một cache chuyển pose và một cache template theo identity nguồn. Native search trả proposal khi Job đã dọn xong. Parent dành phần lease riêng để kiểm định output. Một timeout của worker không làm mất incumbent.

## Chế độ thử

| Arm | Seed native | Phạm vi reuse |
|---|---|---|
| Continue direct | Tìm tiếp đích với Cardinal-Direct từ lịch A1 | Cùng quota, seed và lease của phép so |
| Native cold | Dùng cùng miền góc suy từ nguồn, không nhập bố cục | Template |
| Full, selective, perturbed, destroy | Giữ hoặc giảm nhóm pose theo operator A2 | Seed có thể di chuyển |
| Restart, persistent | Cùng warm-full, mặc định ba slice | Persistent giữ separator, layout, loss và RNG giữa slice cùng đích |
| Blockers | Bỏ nhóm chắn chỗ từ probe AABB rồi thử đặt một mảnh khó | Seed có thể di chuyển và native reinsert |

Thử nghiệm conditioned dùng chung một witness đã được kiểm định, `k+1`, lease 16 giây và 2 seed cho 15 ca. Các đối chứng cold/warm chạy cùng binary và miền góc nguồn. Cardinal-Direct tiếp tục bằng binary đã khóa của nó. Đường anytime tính mọi chi phí tạo nghiệm, nhập nguồn, native search, verifier và cleanup trong cùng ngân sách.

Trong C1 tính thời gian kiểm lại nguồn, cả cold, restart và persistent đều đạt hai lần tăng `k+1` trên `set_000855.json`. Persistent dùng từ hai slice ở 18 action và restart ở 17 action. Full có 14 timeout native trong 20 action đã chạy, còn persistent có 18 no-proposal và hai gain. Kết quả thể hiện lợi ích về tiến trình thực hiện slice. Mức WA cuối trong panel này hòa giữa các biến thể warm. [Cửa sổ và số action thực tế](COMPONENT_ABLATION.md)

Panel bổ sung dùng token archive chạy đủ 16 action mỗi arm. Persistent, restart, full và các biến thể selective, perturbed, destroy, blockers đều đạt 2/16, cùng hai seed của `set_000755.json` mà direct và cold cũng đạt. Persistent có một native timeout và 13 lượt thiếu proposal. Full, selective, perturbed, destroy và blockers có 14 native timeout mỗi arm. Điểm cuối giống nhau trên tám nguồn thử dù các arm trả về theo những đường khác nhau. [Ablation cùng nguồn](COMPONENT_ABLATION.md)

## Hành vi đã kiểm chứng

Trên fixture góc hỗn hợp, blocker loại một pose, preinsert một pose và giữ hai pose nguồn lúc khởi tạo. Proposal đủ hai kit qua R0.7. Chế độ `source-plus-cardinal` giữ góc nguồn và bổ sung bốn hướng cardinal. Trong fixture ba slice với hai hình chữ nhật rộng, restart tạo ba separator, persistent tạo một separator và không khởi tạo lại ở slice hai và ba. Cả hai hết tìm kiếm trong giới hạn và không sinh nghiệm mới. Những fixture này xác minh adapter và lifetime.

Ở A2, warm-full của `set_000755.json` có một candidate-verifier Job vượt lease sau khi native job đã trả. Bản v0.6.3 tách verification khỏi action warm, sau đó xử lý verdict bên parent. Ledger A2 giữ điểm phạt của lượt đó. So sánh `set_000326.json`, `set_000782.json`, `set_000755.json` và `set_000592.json` phải xem cả exact-source C1 và anytime C3. [Nguồn A2](../../V062/A2/WARM_START_RESULTS.md) · [Scorecard thành phần](COMPONENT_ABLATION.md)

## Anytime C3 ở 120 giây

Warm hybrid thực thi 181 action persistent và thêm một bộ ở `set_000147.json`, seed `306331`. Action 10 nâng 24 lên 25 bộ trong 10,118 giây, qua hai native slice. Chuyển nguồn chiếm 1,017 giây. Số pose nguồn giữ nguyên giảm từ 708 lúc nhập còn 200 trong proposal. Trong hybrid warm-angle, persistent giữ nguyên quota ở cả 74 action và blocker giữ nguyên quota ở cả 63 action. Parent hybrid-fit đạt WA thấp hơn hai arm warm trong 62 block mà cả bốn arm đều hợp lệ. Hybrid warm-angle đứng đầu tổng điểm đầy đủ và có 64/64 lượt hợp lệ. Phạm vi của tín hiệu warm độc lập là một input–seed trên panel C3. [Kết quả 120 giây](INTEGRATED_120S_RESULTS.md)
