# Build và pin hai backend native A5

Hai backend dùng source có attribution và build cục bộ. Chạy lệnh từ root của checkout A5 bằng PowerShell, với Python reference của dự án và MinGW-w64 có `g++` trong PATH. Dùng một thư mục build mới và dành khung thời gian riêng cho build ngoài benchmark controlled. [Thiết lập môi trường](../../docs/06_ENVIRONMENT_SETUP.md) · [Đóng góp thành viên](../../experiments/V064/A5/TEAM_NATIVE_EXPANSION.md)

## Lệnh trên Windows

Ví dụ trên laptop chiến dịch, CPU mask `0x80000` là E19 đã xác minh. Khi tái lập ở máy khác, dùng mask đã hiệu chuẩn cho máy đó.

```powershell
$agnWorkspace = (Resolve-Path (Read-Host 'Thu muc workspace')).Path
$env:PYTHONPATH = (Resolve-Path src).Path
$agnPrivate = Join-Path $agnWorkspace 'experiments/V064/A5/private'
$agnBuild = Join-Path $agnPrivate ('native-rebuild-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$agnTeam = Join-Path $agnBuild 'team'
$agnNestCore = Join-Path $agnBuild 'nestcore'

python scripts/r07/v064_team_build.py --workspace $agnWorkspace --output $agnTeam --cxx g++ --seconds 45 --job-affinity-mask 0x80000
if ($LASTEXITCODE -ne 0) { throw 'Team-native build failed' }

& ./nest_cpp/build.ps1 -OutputDirectory $agnNestCore -Compiler g++
```

`v064_team_build.py` dùng Windows Job và ghi `build.json` với flags, compiler, source, executable và trạng thái cleanup. NestCore ghi `build-receipt.json` với flags và hash từng source, kèm `SHA256SUMS` cho executable. Các binary fresh được truyền vào `scripts/r07/v064_campaign.py` qua `--team-binary` và `--nestcore-binary`. Hybrid-fit lấy DLL qua `--verifier-library`. Manifest và harness thu checksum tự động. [Script build Team](v064_team_build.py) · [Script build NestCore](../../nest_cpp/build.ps1) · [Tạo manifest](v064_campaign.py)

## Lệnh compile kernel trên Linux

Từ root checkout, dùng GCC hỗ trợ C++20 và đặt output ngoài cây source muốn công bố.

```bash
mkdir -p results/v064-native
g++ -O3 -std=c++20 -Wall -Wextra -pthread src/adagraph_nest/r07/cpp/v064_sota_solver.cpp -o results/v064-native/v064_team_khoa_v4
g++ -O3 -std=c++14 -Wall -Wextra -Wpedantic nest_cpp/src/main.cpp -o results/v064-native/nestcore-v064
sha256sum results/v064-native/v064_team_khoa_v4 results/v064-native/nestcore-v064 > results/v064-native/SHA256SUMS
```

Đây là đường compile kernel dự kiến. Các receipt benchmark A5 dùng Windows và Windows Job Objects. Linux cần phép đo riêng có deadline, memory cap, cleanup và oracle recheck tương đương.

## Artifact đã đọc lại

Cả hai receipt ghi GCC MinGW-w64 x86_64 UCRT POSIX SEH 13.2.0. Hash dưới đây dùng để truy nguyên lần build đã đo. Kiểm tra lại cho thấy cả hai executable và toàn bộ source được băm trong hai receipt khớp artifact hoặc checkout tương ứng.

| Artifact | Source/flags | SHA-256 của file build đã pin |
|---|---|---|
| `v064_team_khoa_v4.exe` | Phiên bản v4 tại `29fbf93` · `-O3 -std=c++20 -Wall -Wextra -Werror -pthread -static` | `b1a7eeeb1651ac13746f9f83f2d04fed0dce1f0a26a90f88056e625155fe4c84` |
| `nestcore-v064.exe` | Bản nhập `f171cf8` · `-O3 -std=c++14 -Wall -Wextra -Wpedantic -static` | `421ff1bf2678e4867d53d44161d81fda1dfd05f6c57047788129e981edf484ce` |
| `agn_v062_verifier.dll` | Native pair filter đã qualification trong A3, dùng qua bridge hybrid-fit | `d37878736feb689b63972c29fc637ae5a16aa27a0dc48ee71c292378e87e7a3b` |

Biên bản Team ghi HEAD `ad29c80` vì lần build diễn ra ở lane trước khi commit. SHA-256 của C++ đã compile là `4b703d7e00387f2191ebda05a799734ccef03c16680cf9c54fa916c1fbbbafd8`, khớp file C++ tại checkpoint `55e0760`. Bảy file source NestCore cũng khớp receipt. DLL có pin đối chiếu từ build provenance A3. [Pin verifier A3](../../experiments/V063/A3-A4/BUILD_PROVENANCE.json)

Để dựng lại chính source của Team benchmark, dùng worktree tại `ca7da97`. Source mới bổ sung `--profile-phases on` để profile riêng và có SHA khác. D0–D4 tiếp tục dùng binary benchmark đã pin. [Profiling](../../experiments/V064/A5/team-native-profile/README.md)

## Qualification và tái lập test chuyên biệt

Khi đã có executable, hai biến `AGN_V064_TEAM_EXE` và `AGN_V064_TEAM_AFFINITY` bật hai fixture native trong `tests/r07/test_v064_team.py`. Dùng `python -m pytest -q tests/r07/test_v064_team.py` trong phiên dành cho correctness. CLI `v064_team` xuất sự kiện proposal để chẩn đoán. Đường benchmark chấm điểm đi qua coordinator `v064_portfolio` và reference recheck. Standalone `v064_nestcore` có đường admission riêng, cùng R0.7 contract.

Evidence build và test ở đây áp dụng cho Windows Job Objects. C++14 và C++20 có thể được đánh giá compile trên Linux riêng. Qualification Linux còn cần process-tree isolation, deadline, memory cap, ABI và token parity của adapter. Bằng chứng checker của chiến dịch là Python reference R0.7. [Test Team](../../tests/r07/test_v064_team.py) · [Test adapter NestCore](../../tests/r07/test_v064_nestcore.py) · [Đối chiếu nền tảng A3](../../experiments/V063/A3-A4/TEAM_BRANCH_REVIEW.md)
