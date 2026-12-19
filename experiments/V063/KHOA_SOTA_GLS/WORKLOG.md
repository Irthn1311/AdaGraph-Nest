# Nhật ký phát triển & thực nghiệm — `KHOA_SOTA_GLS` (`feature/khoa-work`)

- **Nhánh Git:** `feature/khoa-work`
- **Base commit:** `dfe1adf` (`origin/research/v063-geometry-hybrid-search`)
- **Mục tiêu:** Nâng cấp C++20 `sota_solver.cpp` (GLS `METR`/`Sparrow`, `Smart Swap`, `--seed-layout` warm-start), kết nối `hybrid-fit` verifier vào `sota_native.py` và operator `team-warm` tùy chọn trong `v063_hybrid.py`.
- **Đặc tả thiết kế:** [2026-12-19-sota-gls-warm-design.md](../../../docs/superpowers/specs/2026-12-19-sota-gls-warm-design.md)

---

## Mốc 0 — 2026-12-19 · Khởi tạo nhánh & chốt thiết kế (Spec)

- **Trạng thái môi trường lúc khởi đầu:**
  - Hệ điều hành: Windows (đã có `Python 3.13`, `Git`; chưa có `.venv` trong repo và chưa cài trình biên dịch C++ `g++`).
  - Baseline trên `v063` (`C2`, 20 đề, 30s):
    - `Cardinal-Direct A1`: `351 bộ`, `WA = 45,028836 m²`
    - `Parent hybrid-fit`: `369 bộ`, `WA = 39,140747 m²`
    - `team-native` (`sota_solver.cpp` v2 gốc): `349 bộ`, `WA = 46,273495 m²`
- **Quyết định kỹ thuật:**
  - Chọn Phương án 1: tập trung nâng cấp C++20 `sota_solver.cpp` + `sota_native.py` thay vì `D6` Python (để tránh trần tốc độ Shapely và giữ lợi thế 100% mã nguồn tự viết của nhóm).
  - Mọi cờ mới đều opt-in (`--gls-mode`, `--swap-mode`, `--seed-layout`, `--verifier`) để đảm bảo đo đối chứng ghép cặp chính xác với bản `legacy`.
- **Trạng thái:** Đã viết xong Spec và Plan (`4ef5960`), chuyển sang Task 1 (Environment Setup & Baseline Verification).

---

## Mốc 1 — 2026-12-19 · Task 1: Thiết lập `.venv` Python 3.13, MinGW-w64 `g++` & kiểm chứng Baseline

- **Python `.venv`:**
  - Interpreter: `.venv/Scripts/python.exe` — `Python 3.13.17` (`MSC v.1944 64 bit (AMD64)`)
  - Packages cài đặt (`pip install -e ".[test]" numpy`): `adagraph-nest==0.6.0` (editable), `numpy==2.5.5`, `shapely==2.2.0`, `pytest==9.2.0`
- **Trình biên dịch C++20 (`MinGW-w64 UCRT`):**
  - Package: `BrechtSanders.WinLibs.POSIX.UCRT` `16.2.0-14.0.0-r3` cài tại `C:\WinLibs` (dùng `--location C:\WinLibs` để tránh lỗi `ld.exe` tách đường dẫn có khoảng trắng trong `C:\Users\DANG KHOA\...` ở `default-manifest.o`).
  - Đường dẫn `g++.exe`: `C:\WinLibs\mingw64\bin\g++.exe`
  - Phiên bản: `g++.exe (MinGW-W64 x86_64-ucrt-posix-seh, built by Brecht Sanders, r3) 16.2.0`
  - SHA-256 `g++.exe`: `9C2577EACB115C305D7A1A0B10AA0B16D0B7B697824E151D190C62B21DD2EB8C`
- **Baseline build & hashes:**
  - Nguồn: `src/adagraph_nest/r07/cpp/sota_solver.cpp` (SHA-256: `05B8B3B2B2E73581FFE6EC2E2D8635CD1AFF2E5A59333000571B209270685EF4`)
  - Lệnh build:
    ```powershell
    C:\WinLibs\mingw64\bin\g++.exe -O3 -std=c++20 -pthread -static src/adagraph_nest/r07/cpp/sota_solver.cpp -o "$env:TEMP\agn-khoa-build\sota_solver_base.exe"
    ```
  - Binary tạm (untracked): `$env:TEMP\agn-khoa-build\sota_solver_base.exe` (SHA-256: `D4430F0BD1D4029632243A9341E842C0F54E0DD8CEC091418F6DBE53B56D53BD`)
- **Lưu ý môi trường Windows (`pytest` temp):**
  - Thư mục mặc định `%TEMP%\pytest-of-DANG KHOA` bị `PermissionError: [WinError 5] Access is denied` khi `pytest` quét thư mục tạm; chạy `pytest` trên máy này cần `--basetemp="$env:TEMP\agn-pytest-tmp"` hoặc đặt `$env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"`.
- **Kết quả kiểm thử Baseline:**
  - Không có native binary (`$env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"`):
    - `.\.venv\Scripts\python.exe -m pytest -q tests/r07/test_sota_native.py tests/r07/test_v063_hybrid.py` → `15 passed, 1 skipped in 0.55s` (`test_team_native_binary_and_windows_job_wrapper` skipped).
  - Có `AGN_TEAM_NATIVE_EXE="$env:TEMP\agn-khoa-build\sota_solver_base.exe"`:
    - `.\.venv\Scripts\python.exe -m pytest -v --basetemp="$env:TEMP\agn-pytest-tmp" tests/r07/test_sota_native.py` → `5 passed in 4.93s` (`test_team_native_binary_and_windows_job_wrapper` PASSED, `verify_bytes` VALID).
    - `.\.venv\Scripts\python.exe -m pytest -v --basetemp="$env:TEMP\agn-pytest-tmp" tests/r07/test_v063_hybrid.py` → `11 passed in 0.28s`.
