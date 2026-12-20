# Chuyển bố cục giữa solver

## Kết quả D1 trên witness đã khóa

Team warm được native ghi nhận đã nạp source ở **30/30** lượt. Trung vị số pose gửi mỗi source là **486**. Exact wire retention của 10 nghiệm next-kit có trung vị **0%**, tối đa **9,63%**. Phép đếm ghép multiset theo loại và các tọa độ wire chính xác. Nó ghi nhận pose trùng tuyệt đối, và nhạy với cả thay đổi tọa độ nhỏ. Vì vậy 0% có thể đi cùng source import thành công.

Team warm đạt **10/30** lượt tăng quota, Team cold đạt **6/30**. Bốn chênh lệch thuộc hai input, với hai seed mỗi input. Median time tới gain là 2,55 giây trên 10 lượt warm thành công và 7,69 giây trên sáu lượt cold thành công. Hai thống kê có tập thành công khác nhau. Direct đạt cùng tập 10 block thành công với Team warm.

Packing native full và persistent giữ median 57,89% pose trên nghiệm tăng quota. Destroy giữ 42,25%, selective giữ 25,23%. Cả bốn biến thể và native cold đạt 10/30 trên cùng block. Khoảng 0,95–0,98 giây median dùng cho chuẩn bị source theo receipt warm. Các lượt timeout có receipt `submitted`. Số pose đã được kernel xác nhận chưa rõ với những lượt chỉ có receipt này. [Dữ liệu pose retention](EXPERIMENT_LEDGER/d1-retention.csv) · [So sánh action](STAGNATION_ESCAPE_RESULTS.md)

Đơn vị trao đổi của A5 là byte R0.7 của **incumbent đã admit**, kèm token và identity của bài toán. Engine đích tự dựng trạng thái làm việc. Layout xấp xỉ và trạng thái nội bộ của separator chỉ có giá trị trong action hoặc phiên native sở hữu chúng.

## Hợp đồng và frame

1. Parent giữ `raw`, quota và token `VALID` từ chính invocation hiện hành. `problem_digest`, SHA-256 của byte, model/verifier version và quota ràng buộc đúng nguồn. Chế độ D1 là ngoại lệ nghiên cứu có cờ riêng và witness đã khóa từ archive. [Coordinator](../../../src/adagraph_nest/r07/v064_portfolio.py)
2. `TeamSolver` chuyển verified wire sang `n` và danh sách `(type_index, x, y, theta)` theo thứ tự type đã staging. Góc dùng radian. Polygon khôi phục proper rotation từ mọi đỉnh với gốc ở đỉnh đầu và kiểm residual tối đa `1e-6 mm`. Disk dùng tâm và góc 0. Trong coordinator, source token đi cùng exact source bytes. Native xác nhận `team_seed_loaded`, còn receipt ghi hash wire, hash pose file, số bộ nguồn và số bộ nạp thực tế. [Export và binding](../../../src/adagraph_nest/r07/v064_team.py) · [Import C++](../../../src/adagraph_nest/r07/cpp/v064_sota_solver.cpp)
3. Seed của v4 là movable. Vị trí được phép thay đổi khi tìm đích mới. `--max-k` là cap phía native. Coordinator D1 chỉ chấp nhận proposal đủ đúng `k+1`, còn action anytime có thể admit quota cao hơn nếu có gain và nằm trong cận được phép. Việc nạp được seed xác nhận import, còn tỷ lệ giữ pose cần đối chiếu riêng trên output mới. [TeamSolver](../../../src/adagraph_nest/r07/v064_team.py) · [Kiểm đích ở parent](../../../src/adagraph_nest/r07/v064_portfolio.py)
4. Proposal đi qua Job cleanup và admission độc lập. Verified wire ban đầu vẫn là căn cứ duy nhất để trả incumbent cho đến khi proposal mới có token hợp lệ, đúng byte và đúng hạn. Nếu import bị từ chối, action giao lại quyền cho coordinator. Nếu cleanup chưa xác nhận, coordinator dừng cấp action. [Lease và commit](../../../src/adagraph_nest/r07/v064_reliability.py)

R0.7 dùng tối đa 1 MiB cho input và 8 MiB cho output ở lớp Python. Bridge v4 giới hạn thêm 40.000 pose. Public report chỉ cần tên file development chính thức, metadata cấu hình, số bộ, WA và status. Geometry đầu vào hạn chế phân phối, file byte bố cục, seed, token đầy đủ, đường dẫn máy cá nhân và binary để trong bộ bằng chứng được phân quyền. Checksum do harness và adapter lưu tự động. [Giới hạn parser](../../../src/adagraph_nest/r07/problem.py) · [Hướng dẫn thực nghiệm](../../../docs/07_EXPERIMENT_GUIDE.md)

## Bridge tại checkpoint `55e0760`

| Nguồn → đích | Đường chạy thực tế | Phạm vi chứng cứ |
|---|---|---|
| Cardinal-Direct hoặc Team-native → Team-native v4 | Coordinator chuyển `seed_raw` + `seed_token` vào `TeamSolver`. Mỗi action dựng Job mới. | Fixture native xác minh 3→4 bộ bằng cách dời ít nhất một pose nguồn. D1 là phép so ghép cặp trên witness thực tế. |
| Team-native → warm C++ của PackingSolver | Parent có thể đưa exact-byte incumbent từ Team vào `WarmProposalSolver`, cùng đường wire-to-pose có kiểm quota/token như nguồn Cardinal-Direct. | Bridge dùng token của mọi incumbent admitted. Cần receipt và gain theo cặp engine để kết luận lợi ích của chiều chuyển này. |
| Verified incumbent → D4 hoặc quota frontier | Worker dựng seed theo frame R0.7, kiểm strict, chỉnh near-gap có giới hạn rồi thử thêm một bộ. | Ba snapshot A2 từng import lỗi đã vào được D4/D5 ở A3. Success của import và success của search được ghi riêng. |
| Verified incumbent → D5/D6 | Replay A3 dùng đường dựng seed của repair. Menu A5 ở checkpoint này dispatch D4 và quota frontier. | Dữ liệu D5/D6 là đối chứng lịch sử theo đúng snapshot và lease. |
| Verified incumbent → NestCore | Adapter A5 chạy cold. Target cố định có thể được truyền trong probe. NestCore có thể trở thành nguồn qua incumbent wire do parent admit, còn nội bộ native tự giữ pose qua các thử đích trong cùng lần chạy. | D0 kiểm đầu ra standalone. Khả năng nhận movable seed từ solver khác còn cần giao diện native. |

Hai bridge native dùng cùng verified wire nhưng tự dựng pose theo frame của backend đích. Dữ liệu replay A3 có receipt để kiểm đường import của repair. [Bridge warm của A4](../../../src/adagraph_nest/r07/v063_warm.py) · [Adapter NestCore](../../../src/adagraph_nest/r07/v064_nestcore.py) · [Replay state reconciliation A3](../../V063/A3-A4/GEOMETRY_STATE_RECONCILIATION.md) · [A4 warm search](../../V063/A3-A4/WARM_SEARCH_EXPANSION.md)

Fixture Team dùng ba disk đã qua reference verifier. Khi tất cả tâm nguồn cố định, disk thứ tư thiếu clearance. Kết quả 4 bộ `VALID` chứng minh native có thể dời layout đã nhập trên fixture này. Với cap 3, receipt xác nhận nạp đủ nguồn và adapter giữ 0 proposal mới. [Fixture và assertions](../../../tests/r07/test_v064_team.py)

## Phép đo và liên kết ledger

D1 khóa cùng witness đã xác minh, đích `k+1`, seed `406411` và `406413`, outer 24 giây và action allowance 18 giây theo recipe tại checkpoint. `d1-team-cold` và `d1-team-warm` dùng cùng binary v4 và cap đích. `d1-direct` dùng cùng cửa sổ để tiếp tục engine đương nhiệm. Các arm native cold, full, selective, destroy và persistent dùng bridge warm riêng của PackingSolver. [Danh mục ca](CASE_REGISTRY.json) · [Recipe D1](../../../scripts/r07/v064_campaign.py)

Đọc import overhead, quota được native xác nhận khi nạp, reason nếu import bị từ chối, native wall/CPU, conversion, admission và verified gain. Muốn tính retention, ghép pose trước/sau theo loại và frame, nêu tolerance và cách ghép các bản sao giống nhau. Receipt hiện có số pose hoặc quota nhập và các mốc thời gian. Kết luận về giữ nguyên từng pose cần phân tích bổ sung trên artifact nội bộ.

Bảng conditioned và breakdown import sẽ nằm trong `COMPONENT_ABLATION.md` và `EXPERIMENT_LEDGER/results.csv` với nhãn D1. D2 và D3 ghi công lao chuyển giao theo action thực sự tạo gain từ nguồn được tạo trong invocation, cộng cả chi phí tạo nguồn, import, native search, xác minh và cleanup. Đọc điểm fresh 120 giây tại `INTEGRATED_120S_RESULTS.md` và kiểm tra failure ở `CONTROLLED_REPLAY.md` khi các pha đóng.
