# Bằng chứng thực nghiệm ADA-DO-03

Danh mục ca và seed dùng tên input official. `results.csv` là bản đọc theo input, arm, ngân sách, số bộ, WA, thời gian và trạng thái. Điểm được kiểm lại từ các token oracle độc lập. Mỗi pha có manifest, lịch ghép cặp và checkpoint SQLite cục bộ. Dữ liệu hạn chế phân phối, bố cục, binary và token đầy đủ được giữ trong bộ bằng chứng local.

| Pha | Phạm vi |
|---|---|
| C0 | Correctness và tích hợp native, 12 giây. |
| C1 | Panel chính 15 ca và hai panel E-core, mỗi panel dùng hai seed, exact source chung, đích `k+1`, action 16 giây và outer 24 giây. |
| C2 | Panel 20 ca ở 30 giây. Các ledger admission và component có epoch độc lập. |
| C3 | Fresh 120 giây, panel 32 ca, hai seed ghép cặp. |
| C4 | Replay một P-core, một worker. Bảng giữ riêng hai ca chọn theo C3, replay đội và đối chứng ba arm `c4-team-admission`. |
| C5 | Fresh 300 giây để tìm headroom, so sánh riêng với C3. |

## Chạy lại

Chuẩn bị checkout sạch của commit pha, dữ liệu development đã được cấp quyền và backend theo [build provenance](../BUILD_PROVENANCE.json). Trên laptop, một checkout A1 riêng trỏ tới `bcebaf890346da3db95e6f49ab3f48cdb4e5f588`. `--a1-checkout` nhận đường dẫn checkout đó nếu khác mặc định. Harness ghi hash tự động.

```powershell
$workspace = (Resolve-Path 'E:/DuAn/AdaGraphNest_DHQT').Path
$env:PYTHONPATH = (Resolve-Path src).Path
$private = "$workspace/experiments/V063/A3-A4/private"
python scripts/r07/v063_campaign.py --workspace $workspace --output "$private/c2-replay.json" --phase C2 --arm cardinal-direct --arm parent-reference --arm parent-hybrid --verifier-library "$workspace/artifacts/v062-verifier/agn_v062_verifier.dll"
python -m adagraph_nest.r07.v06_parallel "$private/c2-replay.json" "$private/c2-replay" --profile throughput --workers 6 --slots 6 --core-class performance --host-lock "$workspace/experiments/v06-benchmark.lock"
```

Thay đường dẫn mẫu bằng thư mục chứa `datasets`, `experiments` và `backends`. Giữ cùng manifest, commit và thư mục output khi tiếp tục một pha. Dùng `--profile controlled --workers 1 --slots 1` cho replay một P-core. Với `team-native`, thêm `--arm team-native --team-native-binary <đường-dẫn-exe>`. Cấu hình Windows của arm chỉ gọi một thread. [Build và kiểm tra arm thành viên](../TEAM_BRANCH_REVIEW.md)

Khi R0 báo `aborted_cleanup_unconfirmed`, nó ngừng cấp lượt và chờ các Job đang chạy kết thúc. Sau khi kiểm tra bằng Windows rằng cây tiến trình cũ đã thoát, chạy lại đúng lệnh với `--acknowledge-cleanup-audit`. SQLite giữ điểm của lượt đã kết thúc và chỉ cấp các lượt chưa hoàn tất. Cơ chế này đã được dùng trong C3. [Audit resume](c3-run206-diagnostic.json)

C1 chuẩn bị nguồn bằng `v063_select_cases.py refs` và `v063_conditioned_sources.py`. Ba witness mismatch được lấy theo đúng run 7, 9 và 12 ở A1. Agenda C3/C4/C5 lấy ca từ [registry](../CASE_REGISTRY.json) hoặc dùng `--case` theo danh sách đã khóa. Sau pha, chạy `v063_results.py --workspace $workspace --phase <tên>=<thư-mục-pha> --output <thư-mục-mới-local>` để đối chiếu ledger và tạo bản xuất. Chỉ push các tệp công bố tương ứng.

Để dựng đường cong của các pha đã đóng, dùng Python có Matplotlib chạy `scripts/r07/v063_plot.py <summary-public.json> <gain-curves.png> --phase c3-integrated --phase c5-headroom`. Có thể dùng môi trường phân tích riêng để giữ nguyên interpreter của benchmark.

Để chạy lại `c4-team-admission`, tạo manifest ở commit `4a989e4` với `--phase C4 --case set_000326.json --seed 306331 --arm cardinal-direct --arm team-native --arm team-native-hybrid-fit`. Chỉ định cả `--team-native-binary` và `--verifier-library`. Dùng profile controlled một P-core như trên.

Phép thử C1 dùng witness đã xác minh từ archive có thể thêm `--source-tokens <thư-mục-nguồn>/tokens`. Script chuẩn bị nguồn tự đối chiếu token và byte rồi tạo thư mục này. Manifest pin cả hai. Chế độ này dành cho so theo action định trước. Lượt anytime tự tạo incumbent và tính thời gian xác minh trong ngân sách.

[Cấu hình đã khóa](benchmark-recipes.json) · [Replay verifier/geometry](diagnostics.json) · [Hậu kiểm cutoff C2](c2-cutoff-diagnostics.json) · [Admission C3](c3-run92-diagnostic.json) · [Timeout ngoài và resume C3](c3-run206-diagnostic.json) · [Hậu kiểm nhánh thành viên](team-cutoff-diagnostics.json) · [Điểm theo từng lượt](results.csv)
