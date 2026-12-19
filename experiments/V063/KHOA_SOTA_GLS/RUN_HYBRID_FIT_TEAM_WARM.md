# Hướng dẫn chạy ghép Hướng A + Hướng B (`sota_solver v4` + `agn_v062_verifier.dll` + `v063_hybrid`)

Tài liệu này cung cấp đúng lệnh build và lệnh chạy thực tế (Windows PowerShell + MinGW GCC 16.2.0) để kết hợp:
- **Hướng A:** Bộ kiểm định C++ `agn_v062_verifier.dll` (`--verifier hybrid-fit`, nhanh hơn **4.29×** so với Python trên 20 đề `C2`, 100% parity) + ghép `team-warm` vào `v063_hybrid.py` (`Parent hybrid-fit`).
- **Hướng B:** Bộ giải C++20 `sota_solver v4` (`sparrow + random + legacy` với `cutoff` nhánh cận + `strip compression 350ms` + `micro-polish < 4.0`, đạt **351 bộ / 45.80 m²** trên 20 đề `C2`).

---

## 1. Biên dịch 2 binary native (không commit vào Git)

```powershell
$build = "$env:TEMP\agn-khoa-build"
New-Item -ItemType Directory -Force -Path $build | Out-Null

# 1) Biên dịch sota_solver v4 (C++20, 0 warnings)
& C:\WinLibs\mingw64\bin\g++.exe -O3 -std=c++20 -Wall -Wextra -Werror -pthread -static `
  src/adagraph_nest/r07/cpp/sota_solver.cpp -o "$build\sota_solver.exe"

# 2) Biên dịch agn_v062_verifier.dll (C++20, ABI v1, 0 warnings)
& C:\WinLibs\mingw64\bin\g++.exe -O3 -std=c++20 -shared -Wall -Wextra -Werror -static `
  native/v062_verifier/verifier.cpp -o "$build\agn_v062_verifier.dll"
```

---

## 2. Chạy độc lập `sota_native` với `hybrid-fit` verifier (chạy ngay trên máy hiện tại)

```powershell
$build = "$env:TEMP\agn-khoa-build"
.\.venv\Scripts\python.exe -m adagraph_nest.r07.sota_native `
  datasets/ITHackathon-main/train/set_000019.json `
  --backend-path "$build\sota_solver.exe" `
  --work-dir "$build\run-019" `
  --seconds 30 `
  --seed 306321 `
  --threads 1 `
  --gls-mode sparrow `
  --swap-mode random `
  --move-mode legacy `
  --verifier hybrid-fit `
  --native-library "$build\agn_v062_verifier.dll"
```

---

## 3. Chạy ghép `Parent hybrid-fit + team-warm` (`v063_hybrid.py`) trên máy có `PackingSolver`

Khi có đường dẫn binary `PackingSolver` (thay `<PATH_TO_PACKINGSOLVER>` bên dưới), lệnh sau xuất phát từ nền **`Parent hybrid-fit` (`369` bộ trên `C2`)** và tự động gọi **`sota_solver v4` warm-start (`--seed-layout`)** mỗi khi `PackingSolver` chững lại:

```powershell
$build = "$env:TEMP\agn-khoa-build"
.\.venv\Scripts\python.exe -m adagraph_nest.r07.v063_hybrid `
  datasets/ITHackathon-main/train/set_000019.json `
  --anytime `
  --engine packing-v063 `
  --backend-path "<PATH_TO_PACKINGSOLVER>" `
  --team-backend-path "$build\sota_solver.exe" `
  --team-gls-mode sparrow `
  --team-swap-mode random `
  --team-move-mode legacy `
  --verifier hybrid-fit `
  --native-library "$build\agn_v062_verifier.dll" `
  --policy stagnation-warm `
  --warm-operator team-warm `
  --miss-trigger 2 `
  --time-trigger 16.0 `
  --work-dir "$build\hybrid-warm-019" `
  --seconds 120 `
  --seed 306321
```

> **Lưu ý kiểm thử:** Luôn đặt `$env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"` khi chạy `pytest` trên Windows để tránh lỗi quyền `WinError 5`.
