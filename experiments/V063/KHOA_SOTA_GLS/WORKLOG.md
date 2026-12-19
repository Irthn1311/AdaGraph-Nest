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

---

## Mốc 2 — 2026-12-19 · Task 2: C++20 `sota_solver.cpp` — GLS (`legacy`/`metr`/`sparrow`), `Smart Swap` & `--seed-layout`

- **Thay đổi triển khai:**
  - `src/adagraph_nest/r07/cpp/sota_solver.cpp` (SHA-256 sau sửa: `0E9980727EC401A39DD288676B1C525FCABF373CA5395AB770DC0F57AEF2DC88`):
    - Thêm `GlsMode` (`Legacy`, `Metr`, `Sparrow`), `SwapMode` (`Random`, `Smart`), `SearchOptions`, và CLI `--gls-mode`, `--swap-mode`, `--seed-layout`.
    - Thay trọng số `std::map<std::pair<int,int>, int>` bằng `std::unordered_map<std::uint64_t, double>` với `pair_key(a, b)`.
    - Triển khai `update_gls_weights` (`Legacy` `+1.0`, `Metr` `min(64.0, w + penalty / e_max)` với decay `0.95`, `Sparrow` nhân `min(64.0, w * (1 + 0.5 * penalty / e_max))` và decay `0.90` cho cặp sạch, bảo vệ `e_max == 0`).
    - Triển khai `SwapMode::Smart` trong `Repair::move` (50% chọn blocker va chạm trực tiếp; còn lại chọn top 35% `area_order` hoặc tỉ lệ diện tích `[0.4, 2.5]`; thử xoay `+90°` cho đa giác khác tỉ lệ khung).
    - Triển khai `read_seed_layout` (giới hạn 8 MiB, kiểm tra đủ số lượng từng loại, finite, `theta == 0` với hình tròn, khớp góc catalog `1e-9` kèm fallback `rotate`) và `Incumbent::seed` (nhận seed hợp lệ R0.7 `1.000 mm` mà không yêu cầu `strict_gap = 1.001 mm`, yêu cầu `k > seed_kits` trong `offer`, và phát `{"n":0,"poses":[]}` nếu không vượt `seed_kits`).
  - `tests/r07/test_sota_native.py`: bổ sung 4 test tích hợp native (`test_native_gls_and_smart_swap_modes`, `test_native_invalid_gls_and_swap_modes_fail`, `test_native_seed_layout_advances_and_blocks_echo`, `test_native_seed_layout_accepts_tight_1mm_seed`).
- **TDD RED (trên binary baseline `sota_solver_base.exe`):**
  - Lệnh: `$env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"; $env:AGN_TEAM_NATIVE_EXE = "$env:TEMP\agn-khoa-build\sota_solver_base.exe"; .\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py -k "gls or seed_layout"`
  - Kết quả: `3 failed, 1 passed, 5 deselected in 0.77s` (3 test mới fail với exit code 2 do cờ chưa tồn tại; `test_native_invalid_gls_and_swap_modes_fail` trả nonzero như dự kiến).
- **Biên dịch & TDD GREEN:**
  - Lệnh build (0 warnings với `-Wall -Wextra -Werror`):
    ```powershell
    C:\WinLibs\mingw64\bin\g++.exe -O3 -std=c++20 -Wall -Wextra -Werror -pthread -static src/adagraph_nest/r07/cpp/sota_solver.cpp -o "$env:TEMP\agn-khoa-build\sota_solver.exe"
    ```
  - Binary mới (untracked): `$env:TEMP\agn-khoa-build\sota_solver.exe` (SHA-256: `A8CA729BB6F47DB5F3F6DF6608265A83D89CE034183FD5D317E459DC553C7283`).
  - Lệnh test (có `AGN_TEAM_NATIVE_EXE="$env:TEMP\agn-khoa-build\sota_solver.exe"`):
    - `.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py` → `9 passed in 5.63s`.
  - Lệnh test (không đặt `AGN_TEAM_NATIVE_EXE`):
    - `.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py tests/r07/test_v063_hybrid.py` → `15 passed, 5 skipped in 0.77s`.
  - Smoke test `Repair` trực tiếp qua `--seed-layout` (`--max-k 50 --seconds 2 --seed 13 --threads 1` trên `SOURCE`): `legacy` (`n=36`, `VALID`), `metr` (`n=36`, `VALID`), `sparrow` (`n=36`, `VALID`), `sparrow + smart` (`n=35`, `VALID`).

---

## Mốc 3 — 2026-12-19 · Task 3: Python `sota_native.py` — `extract_seed_layout`, `run_proposal` & cờ CLI

- **Thay đổi triển khai:**
  - `src/adagraph_nest/r07/sota_native.py`:
    - Thêm `GLS_MODES = ("legacy", "metr", "sparrow")`, `SWAP_MODES = ("random", "smart")`, và dataclass `ProposalResult(raw, n, outcome, receipt_path, cleanup_confirmed)`.
    - Triển khai `extract_seed_layout(problem, raw)` phân tích R0.7 JSON qua `parse_output`, từ chối `n == 0` bằng `ContractError`, khôi phục pose tịnh tiến/quay đúng chiều (no-reflection) theo anchor `piece.vertices[0]` (khớp `pt - origin` trong `sota_solver.cpp`) bằng Procrustes 2D (`hypot(u, v) > 0`, max residual `<= 1e-6 mm`), trả `(n, json_bytes)`.
    - Triển khai `run_proposal(...)` (dùng chung helper `_invoke_native` với `search`) để stage `native.json` + `seed.json` tùy chọn, gọi `sota_solver.exe` với `--gls-mode`, `--swap-mode`, `--seed-layout`, `--max-k`, ép `n > seed_n` khi warm-start, serialize R0.7 bytes nhưng không chạy verifier độc lập (tránh xác minh 2 lần khi gọi từ `v063_hybrid.py`).
    - Cập nhật `search(...)` và `main()` thêm `--gls-mode`, `--swap-mode`, `--seed-output`, `--max-k` (giữ tương thích ngược khi bỏ qua tham số mới; ép `token.n > seed_n`).
  - `tests/r07/test_sota_native.py`: bổ sung 6 unit & integration tests (`test_extract_seed_layout_roundtrip_nonconvex_and_circle`, `test_extract_seed_layout_rejects_reflected_or_empty`, `test_search_and_run_proposal_pass_gls_swap_and_seed_flags`, `test_search_warm_end_to_end_native`, `test_run_proposal_skips_verifier_and_enforces_strict_seed_improvement`, `test_main_forwards_gls_swap_seed_output_and_max_k`).
- **TDD RED:**
  - Lệnh: `$env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"; .\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py -k "extract_seed or pass_gls or warm_end_to_end"`
  - Kết quả: `3 failed, 1 skipped, 9 deselected in 0.39s` (`AttributeError: module 'adagraph_nest.r07.sota_native' has no attribute 'extract_seed_layout'` / `'run_proposal'`).
- **TDD GREEN & Regression:**
  - Lệnh (có `AGN_TEAM_NATIVE_EXE="$env:TEMP\agn-khoa-build\sota_solver.exe"`):
    - `.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py tests/r07/test_v063_hybrid.py` → `26 passed in 5.95s` (`15` trong `test_sota_native.py`, `11` trong `test_v063_hybrid.py`).
  - Lệnh (không đặt `AGN_TEAM_NATIVE_EXE`):
    - `.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py` → `9 passed, 6 skipped in 0.94s`.

---

## Mốc 4 — 2026-12-19 · Task 4: Python `sota_native.py` — Tích hợp Verifier `hybrid` / `hybrid-fit`

- **Thay đổi triển khai:**
  - `src/adagraph_nest/r07/sota_native.py`:
    - Thêm `VERIFIERS = ("reference", "hybrid", "hybrid-fit")` và helper `_resolve_verifier(verifier, native_library)` kiểm tra trước khi chạy Job native: từ chối `verifier` lạ, thiếu `native_library`, hoặc đường dẫn không phải file bằng `ValueError`, và tính SHA-256 của thư viện.
    - Cập nhật `_invoke_native(..., verifier="reference")`: khi `verifier != "reference"`, giới hạn `reserve_cap = 4.0` (thay vì `8.0`/`16.0`) để dành thêm thời gian tìm kiếm cho `sota_solver`.
    - Thêm `_verify_hybrid(...)` ghi `candidate.json` vào `verify-XXXX`, gọi `v063_verify_worker` qua `_isolated_python` với `--variant`, `--native-library`, `--native-library-sha256` trong Windows Job (`run_invocation`), lưu `invocation.json`, fail-closed (`cleanup_confirmed=False`) nếu cleanup không xác nhận hoặc `run_invocation` gặp `OSError`, và từ chối timeout / non-zero exit / lỗi runner / token sai `problem_digest`, `verdict != "VALID"`, `n <= seed_n`, `byte_sha256`, hoặc quá `cutoff`. Giữ nguyên đường dẫn `IsolatedVerifier` cho `verifier="reference"`.
    - Cập nhật `search(..., verifier="reference", native_library=None)` và CLI `main()` thêm `--verifier` và `--native-library` (bắt buộc `--native-library` khi `--verifier != reference`).
  - `tests/r07/test_sota_native.py`: bổ sung 5 unit tests (7 test cases có parametrize): `test_search_rejects_hybrid_verifier_without_library`, `test_search_uses_v063_verify_worker_for_hybrid_fit`, `test_search_hybrid_verifier_unconfirmed_cleanup_fails_closed`, `test_search_hybrid_verifier_rejects_timeout_nonzero_and_malformed_token` (`timeout`, `nonzero`, `malformed_token`), `test_main_forwards_verifier_and_native_library`.
- **TDD RED:**
  - Lệnh: `$env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"; .\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py -k "hybrid or verifier"`
  - Kết quả: `7 failed, 2 passed, 13 deselected in 1.02s` (`TypeError: search() got an unexpected keyword argument 'verifier'` và `unrecognized arguments: --verifier hybrid-fit --native-library ...`).
- **TDD GREEN & Regression:**
  - Lệnh (có `AGN_TEAM_NATIVE_EXE="$env:TEMP\agn-khoa-build\sota_solver.exe"`):
    - `.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py tests/r07/test_v063_verify_worker.py tests/r07/test_v063_hybrid.py` → `51 passed, 2 skipped in 7.77s` (`22 passed` trong `test_sota_native.py`, `18 passed, 2 skipped` trong `test_v063_verify_worker.py` do chưa đặt `AGN_V062_TEST_LIBRARY`, `11 passed` trong `test_v063_hybrid.py`).
  - Lệnh (không đặt `AGN_TEAM_NATIVE_EXE`):
    - `.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py` → `16 passed, 6 skipped in 1.47s`.

---

## Mốc 5 — 2026-12-19 · Task 5: Operator `team-warm` tùy chọn trong `v063_hybrid.py`

- **Thay đổi triển khai:**
  - `src/adagraph_nest/r07/v063_hybrid.py`:
    - Thêm `"team-warm"` vào `WARM_OPERATORS` (tự động có mặt trong `OPERATORS`).
    - Thêm `Session._team_warm(self, target, seed, cutoff, incumbent, action_id)` tạo thư mục `team-warm-XXXX`, tính `reserve = min(4.0 if self.args.verifier != "reference" else 6.0, max(0.65, allowance * 0.16))`, gọi `sota_native.run_proposal(...)` với `seed_raw=incumbent.raw`, `max_k=target`, `threads=1`, `gls_mode=self.args.team_gls_mode`, `swap_mode=self.args.team_swap_mode`; fail-closed nếu `proposal.raw is None` hoặc `not proposal.cleanup_confirmed`, còn hợp lệ thì giao cho `self.direct.admit(proposal.raw, target, cutoff, folder / "coordinator-admission")` (không double-verify).
    - Cập nhật `Session.dispatch` định tuyến `operator == "team-warm"` sang `self._team_warm(...)`.
    - Thêm cờ CLI tùy chọn trên `main()`: `--team-backend-path`, `--team-gls-mode {legacy,metr,sparrow}` (mặc định `"sparrow"`), `--team-swap-mode {random,smart}` (mặc định `"smart"`), resolve `--team-backend-path` khi có mặt, và kiểm tra hợp lệ: yêu cầu `--team-backend-path` khi dùng `team-warm` (với `policy in ("warm", "stagnation-warm", "hybrid")` hoặc `--operator team-warm`), không yêu cầu `--warm-backend` khi chỉ dùng `team-warm` (nhưng vẫn yêu cầu `--warm-backend` ở `policy == "hybrid"` vì chu trình vẫn gọi `"blockers"`).
  - `tests/r07/test_v063_hybrid.py`: bổ sung 3 tests (`test_choose_operator_supports_team_warm`, `test_session_dispatch_team_warm_admits_via_parent`, `test_main_requires_team_backend_for_team_warm`).
- **TDD RED:**
  - Lệnh: `$env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"; .\.venv\Scripts\python.exe -m pytest -v tests/r07/test_v063_hybrid.py -k "team_warm"`
  - Kết quả: `3 failed, 11 deselected in 0.67s` (`AssertionError` cho `WARM_OPERATORS`, `AttributeError` khi `dispatch` rơi vào `_warm`, và `argparse` từ chối `team-warm`).
- **TDD GREEN & Regression:**
  - Lệnh (có `AGN_TEAM_NATIVE_EXE="$env:TEMP\agn-khoa-build\sota_solver.exe"`):
    - `.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_v063_hybrid.py tests/r07/test_sota_native.py` → `36 passed in 5.94s` (`14 passed` trong `test_v063_hybrid.py`, `22 passed` trong `test_sota_native.py`).
  - Lệnh (không đặt `AGN_TEAM_NATIVE_EXE`):
    - `.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_v063_hybrid.py` → `14 passed in 0.48s`.
    - `.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_v063_hybrid.py tests/r07/test_sota_native.py` → `30 passed, 6 skipped in 1.32s`.
