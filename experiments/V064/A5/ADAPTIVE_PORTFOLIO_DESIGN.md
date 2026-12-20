# Điều phối portfolio A5

`v064_portfolio` sở hữu incumbent và tuần tự chạy từng Job. Một action có bản ghi menu trước dispatch, lease với các cutoff, outcome sau Job và gain chỉ từ commit đã xác nhận. PackingSolver direct và mở góc chạy exact target. Team-native và NestCore chạy free quota trong anytime, với mục tiêu logic là vượt incumbent. D1 khóa exact target cho mọi arm. Team cold có một lượt sớm trong P1 nếu còn đủ ngân sách cho lượt sau. Những lần chạy chỉ nhận seed từ bố cục đã được admission trong invocation.

| Profile | Quy tắc |
|---|---|
| P0 | Cardinal-Direct và hybrid-fit. `--shared-menu` cho control cùng menu A5. |
| P1 | Team-native C++ v4 với admission độc lập. Direct là đường lui khi cửa sổ team quá ngắn. |
| P2 | Chọn direct trong pha đầu, team cold ở pha giữa và direct ở pha cuối. Chuyển pha dựa trên thời gian dispatch. |
| P3 | Luân phiên chọn đối tác sau các lần miss và khoảng stagnation đủ dài. |
| P4 | Dùng quy tắc của P3, thêm cardinal containment, mật độ đỉnh và tỷ lệ disk để xếp thứ tự action. |
| P5 | Cập nhật verified gain theo giây từ các action đã thực thi trong invocation. Mỗi invocation có tối đa ba probe, 30 giây chiếm dụng probe và tỷ lệ exploration 0,25 khi menu hỗ trợ. |
| P6 | Dùng lựa chọn tĩnh với lý do `learning_unsupported_static` trong trace. |

Quy tắc cửa sổ có hai lần miss, stagnation 9 giây và late guard 6 giây ở D2. Giá trị ở fresh 120 giây lần lượt là hai lần miss, 16 và 12 giây. Các lát theo horizon và cửa sổ guard được pin trong recipe của từng pha. P2 ưu tiên cắt lát tại mốc chia pha khi còn đủ thời gian cho một action. P0, P3, P4 và P5 dùng cùng cách xác định option đủ thời gian trong các panel tương ứng.

Lease planner chia cắt riêng search, drain, conversion, token, admission cleanup và commit. Lượt đầu dự trù verifier theo số placement và số đỉnh ước tính bằng quota đích. Với free quota, planner dùng cận trên đã chứng nhận để ước tính kích thước. Lịch sử latency của chính invocation tăng dự phòng khi cần. Proposal quá lease có thể làm mất gain của action. Incumbent đã xác nhận từ action trước được giữ khi drain an toàn.

### Cách chạy

Trên Windows, build backend theo [hướng dẫn A5](../../../scripts/r07/v064_native_build.md). Dùng checkout sạch và Python tham chiếu của dự án. Đường chạy D1 cần directory private gồm source và token của cùng manifest. Lệnh controller sinh và kiểm các checksum nội bộ.

```powershell
$env:PYTHONPATH = Join-Path $PWD src
python -u scripts/r07/v064_run.py --workspace E:/DuAn/AdaGraphNest_DHQT --start D0 --stop-after D4 --workers 6
```

Lệnh tiếp tục dùng checkpoint SQLite và manifest đã khóa, cùng checkout và số slot cho pha đang chạy. Controlled replay luôn dùng một P-core. Nếu báo cleanup chưa xác nhận, đối chiếu process tree trước khi dùng tham số `--cleanup-audited` cho đúng pha. [Hướng dẫn thực nghiệm](../../../docs/07_EXPERIMENT_GUIDE.md)
