# 06 — Cài đặt và chạy thử

## Môi trường

Môi trường đo tham chiếu: Windows 11 x64, Intel i7-12700H, 16 GB RAM, Python reference 3.13 trong chiến dịch laptop, Windows Job Objects. pyproject.toml khai báo Python >=3.10 và Shapely >=2,<3. Tùy backend native cần đúng Python/ABI. Không suy ra mọi OS hay phiên bản Python đã được đo.

PowerShell từ repo đã clone:

```powershell
py -3.13 -m venv .venv
$python = ".venv/Scripts/python.exe"
& $python -m pip install -e ".[test]"
& $python -m pytest tests/r07 -q
& $python -m adagraph_nest.r07.solve --help
```

Nếu không có Python 3.13, cài Python phù hợp và dùng đường dẫn interpreter thực tế. Optional native tests hoặc lịch sử artifact có thể skip; báo chính xác số test, không xem skip là pass.

## Synthetic smoke (không cần tải dữ liệu cuộc thi)

Tạo input minh họa với một rectangle theo parser R0.7; dùng D0 cố định target 1. Ví dụ PowerShell ghi stdout trực tiếp bằng binary handle để tránh redirection thay encoding, nhất là Windows PowerShell cũ:

```powershell
& $python -c "from pathlib import Path; import json; Path('smoke-input.json').write_bytes(json.dumps(dict(L=6000,W=1500,pieces=[dict(id='A',quantity=1,vertices=[[0,0],[2600,0],[2600,1000],[0,1000]])])).encode('ascii'))"
& $python -c "import subprocess,sys; f=open('smoke-output.json','wb'); p=subprocess.run([sys.executable,'-m','adagraph_nest.r07.solve','smoke-input.json','--engine','D0','--target-k','1','--seconds','10','--seed','0'],stdout=f); f.close(); sys.exit(p.returncode)"
& $python -m adagraph_nest.r07.isolated_verify smoke-input.json smoke-output.json
```

Kiểm verdict VALID, k và digest; valid empty không chứng minh đạt target. Đây là hướng dẫn smoke theo CLI source đã đọc, chưa phải phép tái chạy trên máy thành viên. File test sinh ra không commit.

## Native backend

PackingSolver upstream pin 43062ab1acda30b605fb406e0318a6a2eee1dbb0:
https://github.com/fontanf/packingsolver/tree/43062ab1acda30b605fb406e0318a6a2eee1dbb0

Chọn executable đã build trên máy hoặc bản release phù hợp. Chạy thử thông thường không cần nhập hay đối chiếu SHA-256 thủ công. Các script tái lập campaign lịch sử vẫn tự kiểm tra binary tham chiếu để không trộn phiên bản đã đo. C++ PoC A1 có build riêng trên MSVC 2022, CMake >=3.28, pin sạch và dependency graph của upstream. Đọc hướng dẫn build tại [warm-start report](../experiments/V061/A0-A1/WARM_START_FEASIBILITY.md).

Sparrow và Spyrrow có yêu cầu Rust/Python riêng, xem [v0.5 reproduction](../research/system-v05/PUBLIC_REPRODUCE.md). Không tự thay pin latest; ghi version/build/hash và probe capability thật.

## Chạy ứng viên Cardinal-Direct

Sau khi đã có input R0.7 hợp lệ và đúng binary, đặt biến $inputPath và $backendPath thành đường dẫn thực tế. Mỗi lượt dùng work-dir riêng. Ví dụ dùng Python để giữ stdout bytes:

```powershell
& $python -m adagraph_nest.r07.v061_factorial --help
& $python -c "import subprocess,sys; f=open('cardinal-output.json','wb'); p=subprocess.run([sys.executable,'-m','adagraph_nest.r07.v061_factorial',sys.argv[1],'--backend-path',sys.argv[2],'--work-dir','cardinal-run','--seconds','120','--seed','106101','--rotation','cardinal','--native-engine','direct','--anytime','--engine','packing-v061-factorial'],stdout=f); f.close(); sys.exit(p.returncode)" $inputPath $backendPath
& $python -m adagraph_nest.r07.isolated_verify $inputPath cardinal-output.json
```

Đây là thủ tục chạy riêng, không thay matched harness đo outer deadline chính xác. Ghi resource profile; không coi chạy mẫu nhỏ là kết quả thi.

## Dữ liệu và local workspace

Nguồn đào tạo: https://github.com/miqua2308/ITHackathon. Chỉ dùng dữ liệu có quyền truy cập; không commit dữ liệu thô, raw solver artifacts, local secrets, executable hay venv. Campaign scripts thường cần workspace layout từ owner; đọc tham số và tạo manifest cho host mới. Liên hệ controller để nhận private input/receipt có quyền chia sẻ.
