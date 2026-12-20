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

---

## Mốc 6 — 2026-12-19 · Task 6: Full Regression Suite, Controlled Paired Ablation & Tổng kết

### 1. Toàn bộ bộ kiểm thử `tests/r07`

- **Lệnh chạy (Windows, `.venv` Python 3.13.17, binary Task 2):**
  ```powershell
  $env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"
  $env:AGN_TEAM_NATIVE_EXE = "$env:TEMP\agn-khoa-build\sota_solver.exe"
  .\.venv\Scripts\python.exe -m pytest -q tests/r07
  ```
- **Kết quả:** **`741 passed, 61 skipped in 139.39s (0:02:19)`** (`0 failed`, exit code `0`).
- **Lý do 61 test bị skip (không tính là pass):**
  - Thiếu biến môi trường/build ngoài không kèm trong repo: `AGN_V062_TEST_LIBRARY` (DLL A2 verifier cho `test_v062_native_verifier.py`, `test_v063_fit_wall.py`, `test_v063_verify_worker.py`), `AGN_V062_KERNEL_DLL`, `AGN_R07_D2_EXE`, `AGN_R07_I4_I5_CAMPAIGN`, các pinned native executables/probe dataset (`set_000000`), và thư viện tùy chọn chưa cài trong `.venv` (`ezdxf`, `pymupdf` ở `test_v06_holdout_data.py`).
  - Toàn bộ 22 test trong `tests/r07/test_sota_native.py` và 14 test trong `tests/r07/test_v063_hybrid.py` đều **PASS** (`0 skipped`).

### 2. Thực nghiệm đối chứng ghép cặp (Controlled Paired Ablation — Synthetic Stress Panel)

- **Phạm vi & điều kiện cố định:**
  - Script đối chứng (tạm ngoài Git): `$env:TEMP\agn-khoa-build\ablation_khoa.py` · kết quả JSON: `$env:TEMP\agn-khoa-build\ablation_results.json`.
  - Binary: `$env:TEMP\agn-khoa-build\sota_solver.exe` (SHA-256: `A8CA729BB6F47DB5F3F6DF6608265A83D89CE034183FD5D317E459DC553C7283`), biên dịch từ `src/adagraph_nest/r07/cpp/sota_solver.cpp` (SHA-256: `0E9980727EC401A39DD288676B1C525FCABF373CA5395AB770DC0F57AEF2DC88`).
  - `threads = 1`, seeds cố định `7, 19, 43`, ngân sách `4.0s` mỗi lượt chạy lạnh (cold) và `3.0s` mỗi lượt warm-start `k -> k+1` (`--seed-layout` xuất từ incumbent `legacy+random` cùng `(fixture, seed)` qua `sota_native.extract_seed_layout`, đặt `--max-k k+1`).
  - **100% đầu ra (54/54 lượt: 36 cold + 18 warm)** được serialize qua `adagraph_nest.r07.problem.serialize` và kiểm định độc lập bằng `adagraph_nest.r07.verifier.verify_bytes` (`54/54 VALID`, `0 INVALID`, `0 UNKNOWN`).
- **Bộ 3 synthetic stress fixtures chuẩn R0.7 `6000 × 1500 mm`:**
  1. `synth_l_bracket_disk`: 4 loại, `9` mảnh/bộ (L-bracket lõm + gusset + 2 loại đĩa `r=95, 48`), `A_kit = 0.324620 m²`, cận trên diện tích `27` bộ.
  2. `synth_u_notch_interlock`: 4 loại, `8` mảnh/bộ (U-channel lõm + T-insert + chevron lõm + đĩa `r=55`), `A_kit = 0.397007 m²`, cận trên diện tích `22` bộ.
  3. `synth_q1_high_copy`: 6 loại, `28` mảnh/bộ (đa giác bất quy tắc, stepped bracket lõm, tam giác nhọn, mini U-clip, 2 loại đĩa `r=42, 26`), `A_kit = 0.352112 m²`, cận trên diện tích `25` bộ.

#### Bảng tổng hợp Cold (`4.0s`, 3 fixtures × 3 seeds = 9 lượt/arm)

| Arm | Valid rate | Tổng bộ | Tổng WA (m²) | Trung bình WA (m²) | W / T / L vs `legacy+random` |
|---|---:|---:|---:|---:|---:|
| `legacy+random` | 9/9 (100%) | 61 | 59.168566 | 6.574285 | — (0/9/0) |
| `metr+random` | 9/9 (100%) | 64 | 58.294583 | 6.477176 | 1 / 6 / 2 |
| **`sparrow+random`** | **9/9 (100%)** | **71** | **55.587923** | **6.176436** | **5 / 3 / 1** |
| `sparrow+smart` | 9/9 (100%) | 64 | 58.077424 | 6.453047 | 4 / 4 / 1 |

#### Bảng tổng hợp theo từng Fixture (Cold `4.0s`, tổng 3 seeds)

| Fixture | `legacy+random` (bộ / WA m²) | `metr+random` (bộ / WA m²) | `sparrow+random` (bộ / WA m²) | `sparrow+smart` (bộ / WA m²) |
|---|---:|---:|---:|---:|
| `synth_l_bracket_disk` | 28 / 17.910628 | 33 / 16.287526 | **34 / 15.962905** | 30 / 17.261387 |
| `synth_u_notch_interlock` | 25 / 17.074834 | 24 / 17.471841 | **30 / 15.089801** | 27 / 16.280821 |
| `synth_q1_high_copy` | **8 / 24.183104** | 7 / 24.535216 | 7 / 24.535216 | 7 / 24.535216 |

#### Bảng chi tiết từng lượt Cold (`4.0s`, `threads=1`, 100% `verify_bytes == VALID`)

| Fixture | Seed | `legacy+random` | `metr+random` | `sparrow+random` | `sparrow+smart` |
|---|---:|---:|---:|---:|---:|
| `synth_l_bracket_disk` | 7 | 8 (`6.403037`, `4.05s`) | 13 (`4.779934`, `4.05s`) | 13 (`4.779934`, `4.06s`) | 9 (`6.078416`, `4.05s`) |
| `synth_l_bracket_disk` | 19 | 7 (`6.727657`, `4.06s`) | 7 (`6.727657`, `4.03s`) | **8** (`6.403037`, `4.03s`) | 7 (`6.727657`, `4.05s`) |
| `synth_l_bracket_disk` | 43 | 13 (`4.779934`, `4.04s`) | 13 (`4.779934`, `4.02s`) | 13 (`4.779934`, `4.03s`) | **14** (`4.455314`, `4.04s`) |
| `synth_u_notch_interlock` | 7 | 10 (`5.029934`, `4.04s`) | 9 (`5.426940`, `4.03s`) | **11** (`4.632927`, `4.03s`) | **11** (`4.632927`, `4.03s`) |
| `synth_u_notch_interlock` | 19 | 7 (`6.220954`, `4.03s`) | 7 (`6.220954`, `4.04s`) | **10** (`5.029934`, `4.04s`) | 8 (`5.823947`, `4.03s`) |
| `synth_u_notch_interlock` | 43 | 8 (`5.823947`, `4.04s`) | 8 (`5.823947`, `4.06s`) | **9** (`5.426940`, `4.04s`) | 8 (`5.823947`, `4.05s`) |
| `synth_q1_high_copy` | 7 | 3 (`7.943664`, `4.04s`) | 3 (`7.943664`, `4.02s`) | 3 (`7.943664`, `4.03s`) | 3 (`7.943664`, `4.03s`) |
| `synth_q1_high_copy` | 19 | 2 (`8.295776`, `4.04s`) | 2 (`8.295776`, `4.04s`) | 2 (`8.295776`, `4.02s`) | 2 (`8.295776`, `4.06s`) |
| `synth_q1_high_copy` | 43 | **3** (`7.943664`, `4.04s`) | 2 (`8.295776`, `4.04s`) | 2 (`8.295776`, `4.07s`) | 2 (`8.295776`, `4.04s`) |

#### Bảng chi tiết Conditioned Warm-Start (`k -> k+1`, giới hạn `3.0s`, `threads=1`, `--max-k k+1`, 100% `VALID`)

| Fixture | Seed | `k -> k+1` | `warm:legacy+random` (verdict / out `n` / wall) | `warm:sparrow+smart` (verdict / out `n` / wall) | Nhanh hơn |
|---|---:|---:|---|---|---|
| `synth_l_bracket_disk` | 7 | `8 -> 9` | `VALID` / `9` / `0.54s` | `VALID` / `9` / `0.49s` | `sparrow+smart` |
| `synth_l_bracket_disk` | 19 | `7 -> 8` | `VALID` / `8` / `0.46s` | `VALID` / `8` / `0.35s` | `sparrow+smart` |
| `synth_l_bracket_disk` | 43 | `13 -> 14` | `VALID` / `14` / `1.89s` | `VALID` / `14` / `0.83s` | `sparrow+smart` |
| `synth_u_notch_interlock` | 7 | `10 -> 11` | `VALID` / `11` / `0.27s` | `VALID` / `11` / `0.27s` | `sparrow+smart` (`0.269s` vs `0.271s`) |
| `synth_u_notch_interlock` | 19 | `7 -> 8` | `VALID` / `8` / `1.35s` | `VALID` / `8` / `1.13s` | `sparrow+smart` |
| `synth_u_notch_interlock` | 43 | `8 -> 9` | `VALID` / `9` / `0.68s` | `VALID` / `9` / `0.78s` | `legacy+random` |
| `synth_q1_high_copy` | 7 | `3 -> 4` | `VALID` / `4` / `2.86s` | `VALID` / `4` / `2.87s` | `legacy+random` (`2.862s` vs `2.866s`) |
| `synth_q1_high_copy` | 19 | `2 -> 3` | `VALID` / `3` / `1.43s` | `VALID` / `3` / `1.21s` | `sparrow+smart` |
| `synth_q1_high_copy` | 43 | `3 -> 4` | `VALID` / `4` / `2.23s` | `VALID` / `4` / `2.52s` | `legacy+random` |
| **Tổng / Trung vị** | **9 cặp** | **9/9 đạt** | **9/9** · mean `1.301s` · median `1.350s` · sum `11.707s` | **9/9** · mean `1.161s` · median `0.825s` · sum `10.449s` | **6/9 nhanh hơn** |

### 3. Phân tích trung thực kết quả (Tích cực, Trung tính & Tiêu cực)

1. **`sparrow+random` nổi bật nhất ở chạy lạnh ngắn (`4.0s`):** đạt `71` bộ (`+10` bộ so với `legacy+random` `61`, giảm tổng WA `3.580643 m²` hay `-6.05%`, thắng `5` / hòa `3` / thua `1`), đặc biệt hiệu quả trên hai bài hình lõm L/U (`+6` bộ trên `synth_l_bracket_disk`, `+5` bộ trên `synth_u_notch_interlock`).
2. **Kết quả tiêu cực / trung tính của `Smart Swap` ở `4.0s` cold:** `sparrow+smart` chỉ đạt `64` bộ (`58.077424 m²`, vẫn hơn `legacy+random` `4/4/1` và đạt đỉnh `14` bộ ở `synth_l_bracket_disk` seed `43`), nhưng **thấp hơn `sparrow+random` (`71` bộ)**. Nguyên nhân trực tiếp từ code (`Repair::move`, `sota_solver.cpp:1280-1388`): `Smart Swap` thực hiện `grid.query` + quét `area_order`/tỷ lệ diện tích + tối đa 2 lần `rotate_90` và `eval_pair` cho mỗi move thất bại, làm giảm số sweep GLS thực hiện được trong pha `Repair` ngắn (`~2.48s` còn lại sau pha dựng `1.52s`).
3. **Kết quả trung tính/tiêu cực ở `metr+random` và `synth_q1_high_copy`:**
   - `metr+random` thắng lớn trên `synth_l_bracket_disk` seed `7` (`13` vs `8`), nhưng hòa `6` và thua `2` (`synth_u_notch_interlock` seed `7`: `9` vs `10`; `synth_q1_high_copy` seed `43`: `2` vs `3`).
   - Trên `synth_q1_high_copy` (`28` mảnh/bộ), cả 3 nhánh GLS mới đều hòa hoặc kém `legacy+random` `1` bộ (`7` vs `8`), cho thấy ở số lượng bản sao lớn với budget `4.0s`, thời gian mỗi sweep cao khiến cơ chế GLS chưa kịp tích lũy đủ chu kỳ tách chồng lấn.
4. **Hiệu quả Conditioned Warm-Start (`--seed-layout`):** Cả hai arm warm đều đạt `9/9 (100%)` chuyển đổi `k -> k+1` hợp lệ, trong đó `warm:sparrow+smart` đạt trung vị thời gian tiến `0.825s` (nhanh hơn `38.9%` so với `1.350s` của `warm:legacy+random`, nhanh hơn trên `6/9` cặp, chậm hơn trên `3/9` cặp).

### 4. Giới hạn, Rủi ro & Bước tiếp theo khuyến nghị

- **Giới hạn bằng chứng hiện tại:**
  - Số liệu bảng trên là **synthetic stress panel (`4.0s` / `3.0s`)**, **không** thay thế điểm chuẩn chính thức trên `20` ca `C2` (`30s`) hoặc `32` ca `C3` (`120s`) của dữ liệu development/holdout.
  - Trên máy này chưa mount `datasets/ITHackathon/train` và chưa có `AGN_V062_TEST_LIBRARY` (`agn_v062_verifier.dll`), nên `hybrid-fit` với DLL C++ thật và end-to-end `v063_hybrid` (`team-warm`) trên các đề chính thức chưa được đo trực tiếp (chỉ đã xác minh parity logic & Job wrapper qua 5 unit/integration tests có mock DLL và kiểm thử full `tests/r07`).
  - Mặc định `--team-swap-mode` của `v063_hybrid.py` hiện là `"smart"`; với chạy lạnh ngắn (`4.0s`), `sparrow+random` lại cho kết quả cao hơn `sparrow+smart`.
- **Bước tiếp theo khi mount dataset chính thức & DLL A2:**
  1. Đo đối chứng ghép cặp trên panel `C2` (`20` ca, `30s`, `threads=1`) và `C3` (`32` ca, `120s`, `threads=1`) bằng `scripts/r07/v063_campaign.py` + `adagraph_nest.r07.v06_parallel` (`--profile controlled`), so sánh riêng `team-native (legacy+random)`, `team-native (sparrow+random)`, `team-native (sparrow+smart)` với `--verifier hybrid-fit`, và `Cardinal-Direct A1` / `Parent hybrid-fit`.
  2. Đo `v063_hybrid.py` với `--policy stagnation-warm --warm-operator team-warm --team-backend-path <sota_solver.exe> --verifier hybrid-fit` (thử cả `--team-swap-mode random` và `smart` ở horizon `120s` để kiểm chứng giả thuyết thời gian dài giúp `Smart Swap` bù chi phí mỗi sweep).
  3. Kiểm tra lại `experiments/V063/A3-A4/` giữ nguyên bất biến lịch sử, chỉ cập nhật khi chạy chiến dịch chính thức có manifest & `results.csv` đầy đủ.

---

## Mốc 7 — Final Review Fix Wave

- **Hai lỗi đã khắc phục:**
  1. **Trừ hai lần quỹ dự phòng verifier trong `sota_native.run_proposal` (`src/adagraph_nest/r07/sota_native.py`):** thêm tham số `reserve_for_verifier: bool = True` cho `_invoke_native(...)` và truyền `reserve_for_verifier=False` từ `run_proposal(...)` (khi `False`: đặt `reserve = 0.0`, ngưỡng `total < 0.2`, vẫn giữ `emit_reserve`, `cleanup_reserve` và kiểm tra `native_seconds <= 0.02`; `search(...)` giữ mặc định `reserve_for_verifier=True`).
  2. **UB ép kiểu `double -> int` trong `read_seed_layout` (`src/adagraph_nest/r07/cpp/sota_solver.cpp`):** kiểm tra `n_val > double(pose_limit / p.kit_size)` ngay trong guard trước `const int k = int(n_val);` để JSON dị dạng như `"n": 1e100` ném `std::runtime_error("invalid seed kit count")` và thoát mã khác `0` thay vì UB.
- **Test bổ sung (`tests/r07/test_sota_native.py`):**
  - `test_run_proposal_does_not_double_reserve_verifier_time`
  - `test_native_seed_layout_rejects_huge_n_cleanly`
- **Biên dịch lại C++20 & SHA-256:**
  - Lệnh build (0 warnings với `-Wall -Wextra -Werror`):
    ```powershell
    & C:\WinLibs\mingw64\bin\g++.exe -O3 -std=c++20 -Wall -Wextra -Werror -pthread -static src/adagraph_nest/r07/cpp/sota_solver.cpp -o "$env:TEMP\agn-khoa-build\sota_solver.exe"
    ```
  - `src/adagraph_nest/r07/cpp/sota_solver.cpp` SHA-256: `2165C9FE37D2EDDD09F4D2EA2FF0A8B1B9B170BC1162F63C307241EDF29BA42B`
  - `$env:TEMP\agn-khoa-build\sota_solver.exe` SHA-256: `32BBEA595F980B0C035EFF3764CAFADC6CC201BB36C55D15666985FE79E21C4B`
- **Kiểm thử hồi quy sau sửa:**
  - Có `AGN_TEAM_NATIVE_EXE="$env:TEMP\agn-khoa-build\sota_solver.exe"`:
    ```powershell
    $env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"
    $env:AGN_TEAM_NATIVE_EXE = "$env:TEMP\agn-khoa-build\sota_solver.exe"
    .\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py tests/r07/test_v063_hybrid.py
    ```
    → **`38 passed in 6.82s`** (`24` trong `tests/r07/test_sota_native.py`, `14` trong `tests/r07/test_v063_hybrid.py`).
  - Không đặt `AGN_TEAM_NATIVE_EXE`:
    ```powershell
    $env:PYTEST_DEBUG_TEMPROOT = "$env:TEMP\agn-pytest-tmp"
    .\.venv\Scripts\python.exe -m pytest -q tests/r07/test_sota_native.py tests/r07/test_v063_hybrid.py
    ```
    → **`31 passed, 7 skipped in 1.65s`**.

---

## Mốc 8 — 2026-12-19 · Đối chứng trực tiếp `sota_solver_base.exe` (v0.6.3 cũ) vs `sota_solver.exe` (mới `22bbb51`) ở `10.0s`

- **Lệnh & điều kiện:** `$env:TEMP\agn-khoa-build\compare_base_vs_new.py` · kết quả `$env:TEMP\agn-khoa-build\compare_base_vs_new_10s.json` · 3 synthetic fixtures × 3 seeds `{7, 19, 43}`, `threads = 1`, `10.0s/lượt`, **36/36 (100%)** `verify_bytes == VALID`.

| Cấu hình | Valid | Tổng bộ | Tổng WA (`m²`) | ΔWA vs `base` | W / T / L vs `base` |
|---|---:|---:|---:|---:|---:|
| `base (v063 old)` | 9/9 | 73 | `55.173243` | — | — |
| `new: metr+random` | 9/9 | 74 | `54.803728` | `-0.369515` (`-0.67%`) | 2 / 5 / 2 |
| `new: sparrow+random` | 9/9 | 63 | `58.591712` | `+3.418469` (`+6.20%`) | 1 / 4 / 4 |
| **`new: sparrow+smart`** | **9/9** | **80** | **`52.394197`** | **`-2.779046` (`-5.04%`)** | **3 / 5 / 1** |

- **Theo từng fixture (`10.0s`, tổng 3 seeds):**
  - `synth_l_bracket_disk`: `base=38` | `metr+random=39` | `sparrow+random=31` | `sparrow+smart=38`
  - `synth_u_notch_interlock`: `base=26` | `metr+random=27` | `sparrow+random=24` | **`sparrow+smart=33`** (`+7` bộ!)
  - `synth_q1_high_copy`: `base=9` | `metr+random=8` | `sparrow+random=8` | `sparrow+smart=9`

- **Phát hiện quan trọng:** Đúng như giả thuyết ở Mốc 6, khi tăng budget từ `4.0s → 10.0s`, **`sparrow+smart` đảo chiều vượt lên đứng đầu** (`80` vs `73` bộ, đặc biệt trên bài lõm lồng nhau `synth_u_notch_interlock` tăng `+7` bộ: `33` vs `26`). Tuy nhiên độ dao động theo seed vẫn lớn (ví dụ `sparrow+random` tụt từ `71` ở 4s xuống `63` ở 10s), và chưa đo trên dataset thật `ITHackathon` (`C2`/`C3` 30s/120s).

---

## Mốc 9 — 2026-12-19 · Đo đối chứng trên **20 đề chính thức `C2`** (`datasets/ITHackathon-main/train`)

- **Điều kiện cố định:** `seed = 306321`, `28.75s` solver time/lượt (khớp manifest `C2`), `threads = 1`, `4` worker song song trên host `12` luồng, **60/60 (100%)** đầu ra được serialize và kiểm định độc lập bằng `verify_bytes == VALID`.
- **Script & dữ liệu (ngoài Git):** `$env:TEMP\agn-khoa-build\run_c2_real.py` · `$env:TEMP\agn-khoa-build\c2_real_results.csv` · `$env:TEMP\agn-khoa-build\c2_real_results.json`.

### Bảng tổng hợp 20 đề `C2` chính thức (`28.75s`, `seed = 306321`)

| Cấu hình | Valid | Tổng bộ | Tổng WA (`m²`) | W / T / L vs `base` | W / T / L vs `hist A1` | W / T / L vs `hist HF` |
|---|---:|---:|---:|---:|---:|---:|
| **`base` (`sota_solver_base.exe`, v0.6.3 cũ)** | 20/20 | 347 | `47.172753` | — | 2 / 9 / 9 | 0 / 4 / 16 |
| **`new: sparrow+random`** | **20/20** | **350** | **`46.316462`** | **3 / 17 / 0** | 2 / 10 / 8 | 0 / 4 / 16 |
| `new: sparrow+smart` | 20/20 | 347 | `47.023286` | 1 / 18 / 1 | 2 / 10 / 8 | 0 / 4 / 16 |
| *Ref lịch sử `hist: team-native old`* | *20/20* | *349* | *`46.273494`* | — | — | — |
| *Ref lịch sử `hist: cardinal-direct A1`* | *20/20* | *351* | *`45.028836`* | — | — | — |
| *Ref lịch sử `hist: parent-hybrid-fit`* | *20/20* | *369* | *`39.140747`* | — | — | — |

*(Lưu ý: `hist` là số liệu tham chiếu từ máy đo gốc của team trong `experiments/V063/A3-A4/EXPERIMENT_LEDGER/results.csv`, khác phần cứng/tải nên chỉ dùng đối chiếu mô tả; phép so nhân quả trực tiếp cùng máy là `base` vs `new: sparrow+random` vs `new: sparrow+smart`.)*

### Chi tiết các đề có chênh lệch giữa `base` và `new`

| Input | `base` (cũ) | `new: sparrow+random` | `new: sparrow+smart` | Ghi chú |
|---|---:|---:|---:|---|
| `set_000076.json` | 14 (`2.865206`) | **15 (`2.427007`)** | **15 (`2.427007`)** | `+1` bộ (`-0.438199 m²`) |
| `set_000130.json` | 33 (`2.074182`) | **34 (`1.864309`)** | 33 (`2.074182`) | `+1` bộ (`-0.209873 m²`) |
| `set_000326.json` | 31 (`2.545230`) | **32 (`2.337011`)** | 31 (`2.545230`) | `+1` bộ (`-0.208219 m²`) |
| `set_000592.json` | 24 (`2.070423`) | 24 (`2.070423`) | 23 (`2.359155`) | `smart` giảm `-1` bộ |

*(16 đề còn lại hòa tuyệt đối cả 3 arm.)*

### Đánh giá khách quan trên đề thi thật

1. **`new: sparrow+random` cải thiện rõ ràng và ổn định trên đề thi thật:** Bất bại trước bản cũ (`3` thắng / `17` hòa / `0` thua, `+3` bộ, giảm `-0.856291 m²` / `-1.82%` WA), và thu hẹp khoảng cách với `hist: cardinal-direct A1` xuống chỉ còn **1 bộ** (`350` vs `351`).
2. **`Smart Swap` chưa đem lại lợi ích ròng ở `28.75s` trên đề thật:** `sparrow+smart` đạt `347` bộ (`1/18/1`, thua `sparrow+random` `3` bộ). Nên đổi khuyến nghị mặc định cho `team-native`/`team-warm` sang `sparrow+random` khi ngân sách ngắn `<= 30s`.
3. **Khoảng cách lớn vẫn nằm ở việc so với `PackingSolver + hybrid-fit`:** Trên cùng 20 đề `C2`, `hist: parent-hybrid-fit` đạt `369` bộ (`39.140747 m²`, thắng cả 3 arm `sota_solver` `16` đề, hòa `4`, thua `0`). Đòn bẩy lớn nhất tiếp theo cho `sota_solver.cpp` là cải tiến **hàm tách chồng lấn & lượng giác trực tiếp / dịch chuyển trục kiểu `LS-DT`** và **chạy đo 120s (`C3`)** cùng `hybrid-fit` verifier.

---

## Mốc 10 — 2026-12-19 · Thử nghiệm `sota_solver v3` (`--move-mode fits`: FITS/LS-DT + Coordinate Polish + ILS Cluster Kick) — Kết quả âm & rút mặc định về `legacy`

- **Thay đổi đã thực hiện (`0bd74ef`, `e9057c3`, `4ac04ce`):**
  1. Đổi mặc định `--team-swap-mode` trong `src/adagraph_nest/r07/v063_hybrid.py` từ `"smart"` sang `"random"` (`0bd74ef`, khớp kết quả Mốc 9).
  2. Viết spec (`docs/superpowers/specs/2026-12-19-sota-fits-lsdt-design.md`) và kế hoạch (`docs/superpowers/plans/2026-12-19-sota-fits-lsdt-plan.md`), triển khai `--move-mode legacy|fits` trong `src/adagraph_nest/r07/cpp/sota_solver.cpp` (`4ac04ce`): cache `boxes`, cắt sớm pha dựng (`min(2.5s, 12%)`), snapping tiếp xúc theo AABB của 6 hàng xóm × 3 góc, lấy mẫu thiên hướng góc vuông (75%), coordinate polish 4 mức (`6.0, 2.0, 0.6, 0.15 mm`), và ILS cluster disruption (tối đa 4 lần kick).
  3. Biên dịch sạch 0 warning (`C:\WinLibs\mingw64\bin\g++.exe -O3 -std=c++20 -Wall -Wextra -Werror -pthread -static`) và review độc lập **Approved** (0 lỗi Critical/Important; 3 ghi chú nhỏ gồm `best_near_layout` không reset khi thu hẹp `effective_length`).
  - `src/adagraph_nest/r07/cpp/sota_solver.cpp` SHA-256: `4EBCDAEC51CC03B29D7BDE6EC2D3BA1D4F497E917EF56CE02C2BF6AA3E169A0B`
  - `$env:TEMP\agn-khoa-build\sota_solver.exe` SHA-256: `866CBC224F9A7B862E9D3314A80D430E28AC0269AC8D77162BFA8B6D1D0B0264`

### Kết quả đo đối chứng trên **20 đề chính thức `C2`** (`28.75s`, `seed = 306321`, `threads = 1`, `40/40 VALID`)

- **Script & dữ liệu (ngoài Git):** `$env:TEMP\agn-khoa-build\run_c2_v3.py` · `$env:TEMP\agn-khoa-build\c2_v3_results.json`.

| Cấu hình | Valid | Tổng bộ | Tổng WA (`m²`) | W / T / L vs `base` | W / T / L vs `v2` | W / T / L vs `hist HF` |
|---|---:|---:|---:|---:|---:|---:|
| `base` (`sota_solver_base.exe`) | 20/20 | 347 | `47.172753` | — | — | 0 / 4 / 16 |
| **`v2: sparrow+random+legacy`** *(Giữ mặc định)* | **20/20** | **350** | **`46.316462`** | **3 / 17 / 0** | — | 0 / 4 / 16 |
| `v3: fits+sparrow+random` *(Thụt lùi)* | 20/20 | 344 (`-6`) | `48.723922` (`+2.41`) | 1 / 15 / 4 | 1 / 13 / 6 | 0 / 3 / 17 |
| `v3: fits+metr+random` *(Thụt lùi)* | 20/20 | 344 (`-6`) | `48.121609` (`+1.81`) | 0 / 17 / 3 | 0 / 15 / 5 | 0 / 4 / 16 |

- **Các đề biến động của `v3: fits+sparrow+random` so với `v2: sparrow+random`:**
  - Thắng (`+1` bộ): `set_000782.json` (`27 → 28`, WA `2.171340 → 1.918426`).
  - Thua (`-1` đến `-2` bộ): `set_000076.json` (`15 → 14`), `set_000092.json` (`14 → 13`), `set_000130.json` (`34 → 32`), `set_000326.json` (`32 → 31`), `set_000583.json` (`8 → 7`), `set_000592.json` (`24 → 23`).

### Phân tích nguyên nhân gốc rễ & hành động khắc phục ngay

1. **Bùng nổ số lần gọi `cost()` trong mỗi `move()`:** `Legacy` gọi ~`24` lần `cost()`/mảnh; `Fits` gọi tối đa `6 × 4 × 3 = 72` lần snapping + `14` random + `16` coordinate polish = **~102 lần `cost()`/mảnh** (chậm hơn ~4–5× mỗi sweep), làm giảm mạnh số vòng GLS trong `28.75s`.
2. **Snapping theo AABB không khớp đa giác lõm/bất quy tắc:** Đặt mảnh bám cạnh hình chữ nhật bao (AABB) của hàng xóm thường để hở khoảng chết hoặc rơi vào chồng lấn, tốn 72 lần tính `cost()` mà ít mang lại vị trí khớp khít thật.
3. **Cắt quá mạnh pha dựng ban đầu (`min(2.5s, 12%)` so với `min(6.0s, 30%)`):** Giảm số bộ khởi tạo `k` trước khi vào repair ở các đề nhiều mảnh (`set_000130`, `set_000592`).
4. **Hành động kỷ luật ngay lập tức:** Đưa mặc định `--team-move-mode` trong `src/adagraph_nest/r07/v063_hybrid.py` về lại `"legacy"` (giữ `"fits"` chỉ như cờ thử nghiệm opt-in để tái lập kết quả âm). Kiểm thử lại `tests/r07/test_sota_native.py` + `tests/r07/test_v063_hybrid.py` → **`40 passed in 6.99s`**.

---

## Mốc 11 — 2026-12-19 · Kết hợp Hướng A (`agn_v062_verifier.dll`) + Hướng B (`sota_solver v4`: `cutoff` + `strip 350ms` + `micro-polish < 4.0`)

- **Hướng A — Build & kiểm định `agn_v062_verifier.dll` tại chỗ:**
  - Biên dịch `native/v062_verifier/verifier.cpp` với `C:\WinLibs\mingw64\bin\g++.exe -O3 -std=c++20 -shared -Wall -Wextra -Werror -static` → 0 warnings.
  - `$env:TEMP\agn-khoa-build\agn_v062_verifier.dll` SHA-256: `982943724673089E281BCB3094AC50D54841142304F845061429702F34A284CD`.
  - Test `pytest -q tests/r07/ -k "verifier or hybrid"` → **`92 passed, 33 skipped in 17.87s`**.
  - Smoke test end-to-end `sota_native --verifier hybrid-fit --native-library agn_v062_verifier.dll` trên `set_000019.json` (`5s`) → `n=18`, `outcome=verified`, `cleanup_confirmed=true`, `exit=0`.
  - Đóng gói hướng dẫn chạy ghép `Parent hybrid-fit + team-warm` tại `experiments/V063/KHOA_SOTA_GLS/RUN_HYBRID_FIT_TEAM_WARM.md`.

- **Hướng B — Nâng cấp `sota_solver.cpp` v4 (tối ưu sạch không phình chi phí `cost()`):**
  1. **Branch-and-bound `cutoff`** trong `Repair::cost(id, pose, ignore, cutoff)` và vòng quét xung đột `optimize()` (`cutoff = 1e-18`), dừng ngay `grid.query` khi tổng phạt đã `>= cutoff` (giữ nguyên `cutoff = inf` cho `anneal_trial` để bảo toàn SA).
  2. **Micro-polish có điều kiện (`0 < score < 4.0`):** Chỉ chạy tối đa 8 bước dịch trục nhỏ (`1.2 mm`, `0.3 mm`, có `cutoff = score`) khi mảnh gần như hết chồng lấn (`< 2 mm`).
  3. **Tăng ngân sách `strip compression`** từ `130ms → 350ms` trong `optimize()` để các đề nhiều bộ (`20–36` bộ) kịp dựng xong dải trước khi nén; đồng thời dọn 2 ghi chú nhỏ của reviewer ở v3 (`target_count` và reset `best_near_layout` khi thu hẹp `effective_length`).
  - `src/adagraph_nest/r07/cpp/sota_solver.cpp` SHA-256: `DC780E87286F641210478EA3851D48474E578B54AD0958DC35E1233E02EE5CE1`
  - `$env:TEMP\agn-khoa-build\sota_solver.exe` SHA-256: `6A7EF763CB1EB6BA0250C7F9120F0153C80F232D50B5D37854831E3F4759DDDB`
  - Test `test_sota_native.py` + `test_v063_hybrid.py` → **`40 passed in 7.44s`**.

### Kết quả đo đối chứng `sota_solver v4` + `agn_v062_verifier.dll` trên **20 đề chính thức `C2`** (`28.75s`, `seed = 306321`, `threads = 1`)

- **Script & dữ liệu (ngoài Git):** `$env:TEMP\agn-khoa-build\run_c2_v4.py` · `$env:TEMP\agn-khoa-build\c2_v4_results.json`.

| Cấu hình | Valid | Parity DLL | Tổng bộ | Tổng WA (`m²`) | W / T / L vs `base` | W / T / L vs `v2` | W / T / L vs `hist HF` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base` (`v0.6.3` cũ) | 20/20 | — | 347 | `47.172753` | — | — | 0 / 4 / 16 |
| `v2: sparrow+random` | 20/20 | — | 350 | `46.316462` | 3 / 17 / 0 | — | 0 / 4 / 16 |
| **`v4: sparrow+random+fast`** *(Kỷ lục mới)* | **20/20** | **20/20 (100%)** | **351 (+4)** | **`45.800716` (-1.37)** | **4 / 16 / 0** | **2 / 17 / 1** | **0 / 6 / 14** |
| *Ref lịch sử `hist: cardinal-direct A1`* | *20/20* | — | *351* | *`45.028836`* | — | — | — |
| *Ref lịch sử `hist: parent-hybrid-fit`* | *20/20* | — | *369* | *`39.140747`* | — | — | — |

- **Điểm nổi bật:**
  - **Thắng 2 đề lớn trước `v2` và bắt kịp `Parent hybrid-fit`:** `set_000019.json` (`19 → 20` bộ, WA `2.257495 → 1.902627`), `set_000205.json` (`18 → 19` bộ, WA `2.326492 → 1.955742`); nâng số đề hòa `Parent hybrid-fit` từ `4/20 → 6/20` và **bằng tổng số bộ `Cardinal-Direct A1` (`351` bộ)**.
  - **1 đề dao động nhẹ so với `v2`:** `set_000130.json` (`34 → 33` bộ, vẫn hòa `base`).
  - **Tốc độ kiểm định thực tế của `agn_v062_verifier.dll` trên 20 bài `C2`:** tổng **`158.58s`** so với **`679.70s`** của `verify_bytes` Python (**nhanh hơn `4.29×`**, đạt **20/20 parity tuyệt đối**; các bài lớn nhanh tới `16.1×`–`20.2×`).

---

## Mốc 12 — 2026-12-20 · Đẩy `feature/khoa-work` (`50c7c0f`) & thử nghiệm `sota_solver v5` (rút ngân sách pha dựng + tăng mức `y` `Builder`) — Hoàn nguyên về `v4`

- **Đã đẩy nhánh lên remote:** `git push -u origin feature/khoa-work` → xác minh `git ls-remote`: `50c7c0ff95f9b6023bbba9d335c9624dae92ed65 refs/heads/feature/khoa-work`.
- **Chẩn đoán thời điểm tìm ra `k` của `v4` (5 đề `C2`, `28.75s`, `seed = 306321`):**
  - `set_000042.json`: `n=30` ở `1.20s`, đứng yên đến `10.92s`, `n=31` ở `16.07s`, `n=32` ở `23.48s`.
  - `set_000130.json`: `n=30` ở `1.22s`, đứng yên đến `10.92s`, `n=32` ở `10.93s`, `n=33` ở `13.01s`, `n=34` ở `26.64s`.
  - `set_000782.json`: `n=25` ở `0.21s`, đứng yên đến `10.92s`, `n=26` ở `11.97s`, `n=27` ở `22.96s`.
  - `set_000241.json`: `n=8` ở `2.69s` (mốc cuối).
  - `set_000157.json`: `n=10` ở `2.50s` (mốc cuối).
- **Giả thuyết `v5`:** Cắt pha dựng `threads == 1` xuống `min(6.0s, 22%)` + early-stop sau `6` lượt `stagnant` (tối thiểu `min(3.0s, 15%)`), tăng `limit` mức `y` của `Builder::place()` từ `16/24 → 24/32`, và tăng `slice` từ `275ms → 400ms`.
- **Kết quả đo đối chứng 20 đề chính thức `C2`** (`28.75s`, `seed = 306321`, `threads = 1`, `verify_hybrid` + đối chiếu `verify_bytes`):
  - Script & dữ liệu (ngoài Git): `$env:TEMP\agn-khoa-build\run_c2_v5.py` · `$env:TEMP\agn-khoa-build\c2_v5_results.json`.

| Cấu hình | Valid | Tổng bộ | Tổng WA (`m²`) | W / T / L vs `v4` |
|---|---:|---:|---:|---:|
| **`v4: sparrow+random+fast`** *(Giữ làm bản chuẩn)* | **20/20** | **351** | **`45.800716`** | — |
| `v5: sparrow+random+fast+budget` *(Hoàn nguyên)* | 20/20 | 349 (`-2`) | `46.297667` (`+0.50`) | 0 / 18 / 2 |

- **Hai đề bị tụt so với `v4`:** `set_000326.json` (`32 → 31`), `set_000592.json` (`24 → 23`). Cả hai đều là đề lớn (`24–32` bộ), việc cắt sớm pha dựng và tăng `limit` mức `y` đã giảm đa dạng các bản dựng `tile`/`interleave` khởi tạo cho `Repair`.
- **Quyết định kỷ luật:** Hoàn nguyên `src/adagraph_nest/r07/cpp/sota_solver.cpp` về nguyên bản **`v4` (`50c7c0f`, SHA-256 `DC780E87286F641210478EA3851D48474E578B54AD0958DC35E1233E02EE5CE1`)** và biên dịch lại sạch 0 warning (`sota_solver.exe` SHA-256: `F7E3996CF2BBF5C3C76ED7A29F94AEF67DB9B6F49FFFFC037FC33CAC122FC513`).
- **Kết luận cho bước tiếp theo:** Trên `C2` (`28.75s`, `1` luồng), `sota_solver` đã chạm trần rõ rệt quanh **`349–351` bộ** (bằng `Cardinal-Direct A1`). Muốn tiến xa lên mốc **`369` bộ**, hai đòn bẩy thật duy nhất còn lại là: (1) chạy ghép **`Parent hybrid-fit + team-warm`** theo `RUN_HYBRID_FIT_TEAM_WARM.md` trên máy có `PackingSolver`, hoặc (2) xây dựng lõi hình học **NFP / Minkowski-sum sliding** thực thụ thay cho lấy mẫu ngẫu nhiên.

---

## Mốc 13 — 2026-12-20 · Giai đoạn 1 & 2: Tái lập `Parent hybrid-fit` tại chỗ (`dec08974`) & đối chứng ghép cặp thực sự với `team-warm (sota_solver v4)`

- **Giai đoạn 1 — Cài đặt & xác minh `PackingSolver` tại chỗ (ngoài Git):**
  - Đã tải bản release chính thức `packingsolver-windows-x64.zip` (`dec0897426c7c2e75d0118cbb544a10f54f821e0`) về `$env:TEMP\agn-khoa-build\ps-bin\packingsolver-windows-x64\packingsolver_irregular.exe` (SHA-256: `0CAA7E5DE27DEF75A54C5A9E7079B487CC1284B2FD2298B84E55CC5768DD044E`).
  - **Minh bạch pin:** Giữ nguyên kiểm tra `WINDOWS_BINARY_SHA256 = "1d587164..."` trong repo (không sửa/bỏ qua kiểm tra pin). Script đối chứng `$env:TEMP\agn-khoa-build\run_c2_ps_hybrid_warm.py` chỉ gọi binary `dec08974` để đo ghép cặp **cùng máy, cùng binary, cùng `agn_v062_verifier.dll`**.
  - Smoke test trên `set_000019.json` (`10s`, `--use-local-search-direct-trigonometry true`): `rc=0`, `VALID n=20`, `WA=1.902627`.

- **Giai đoạn 2 — Benchmark ghép cặp 20 đề chính thức `C2`** (`30.0s/đề`, `seed = 306321`, `workers = 4`, `PS=dec08974`, `agn_v062_verifier.dll`, `sota_solver v4` `sparrow+random+legacy`, `miss_trigger=1, time_trigger=2.0`):
  - Dữ liệu (ngoài Git): `$env:TEMP\agn-khoa-build\c2_ps_hybrid_warm.json`.

| Cấu hình | Tổng bộ (20 đề `C2`) | Tổng WA (`m²`) | W / T / L vs `ps-hybrid-fit` | `team-warm` thắng/gọi |
|---|---:|---:|---:|---:|
| *Ref lịch sử `parent-hybrid-fit (43062ab1)`* | *369* | *`39.140747`* | — | — |
| **`local: ps-hybrid-fit (dec08974)`** | **363** | **`41.024196`** | — | — |
| `local: ps-hybrid-fit + team-warm (v4)` | 362 | `41.619584` | 0 / 19 / 1 | **0 / 5** |
| *Đối chiếu: `sota_solver v4` độc lập (`28.75s`)* | *351* | *`45.800716`* | — | — |

- **Kết luận khoa học quan trọng nhất của cả nhánh:**
  1. **`ps-hybrid-fit` (bản `PackingSolver` + `agn_v062_verifier.dll` nhanh `4.29×`) đã tái lập thành công ngay trên máy này** (`363` bộ, hòa đúng `15/20` đề với `histHF` gồm `set_000130: 36/36`, `set_000042: 34/34`, `set_000019: 20/20`, `set_000076: 16/16`, `set_000157: 11/11`, `set_000241: 9/9`).
  2. **Ghép `team-warm (sota_solver v4)` vào `PackingSolver` KHÔNG phá băng được ở `30s` (`0/5` lần thắng):** do bố cục `k` bộ mà `PackingSolver` tạo ra đã xếp khít bằng lượng giác trực tiếp, nên `sota_solver v4` (lấy mẫu ngẫu nhiên) không tìm được khe nhét bộ `k+1`.
  3. **Chuyển ngay sang Giai đoạn 3:** Thay đổi thực sự ở **cách di chuyển hình học trong `sota_solver.cpp`** (chiếu/trượt tiếp xúc chính xác theo hướng vectơ tách chồng lấn & cạnh đa giác thật, thay vì chỉ lấy mẫu ngẫu nhiên hoặc 72 bước snapping AABB mù như `v3`).

---

## Mốc 14 — 2026-12-20 · Giai đoạn 3: `sota_solver v6` (`--move-mode slide`: trượt giải phóng chồng lấn + dò nhị phân thụt vào hốc lõm)

- **Thay đổi trong repo (`src/adagraph_nest/r07/cpp/sota_solver.cpp`, `src/adagraph_nest/r07/sota_native.py`):**
  - Giữ nguyên **`legacy` (`v4`, `351` bộ)** làm mặc định.
  - Bổ sung tùy chọn **`--move-mode slide`**: tìm **1 hàng xóm chặn nặng nhất (`blocker`)**, chọn hướng dịch ngang/dọc ngắn nhất còn nằm trong tấm vải để tách hẳn khỏi `blocker`, và nếu cải thiện thì **dò nhị phân ngược lại 5 bước** để mảnh lõm bám sát biên hốc (tối đa ~`6` lần `cost()`, nhẹ hơn **~17×** so với `v3`).
  - Biên dịch sạch 0 warning (`sota_solver.cpp` SHA-256: `CB149BB251D555CEFD54440BDC3FC90924CBEE5AAD544EF9950B121B717B76BD`, `sota_solver.exe` SHA-256: `7696768A7A7B9F9C9AD6105A9525395AE72F31AEB1478760A99F35BEBEFD8FD0`).
  - Test `test_sota_native.py` + `test_v063_hybrid.py` → **`40 passed in 7.27s`**.

### Kết quả đo đối chứng 20 đề chính thức `C2` (`28.75s`, `seed = 306321`, `threads = 1`, `20/20 VALID`)

| Cấu hình | Valid | Tổng bộ | Tổng WA (`m²`) | W / T / L vs `base` | W / T / L vs `v4` |
|---|---:|---:|---:|---:|---:|
| `base` (`v0.6.3` cũ) | 20/20 | 347 | `47.172753` | — | — |
| `v3: fits` *(AABB 72 thử)* | 20/20 | 344 | `48.723922` | 1 / 15 / 4 | — |
| **`v4: sparrow+random+legacy`** *(Mặc định)* | **20/20** | **351** | **`45.800716`** | **4 / 16 / 0** | — |
| **`v6: sparrow+random+slide`** *(Opt-in)* | **20/20** | **350** | **`46.144136`** | **4 / 15 / 1** | **2 / 15 / 3** |
| *`local: ps-hybrid-fit (dec08974)`* | *20/20* | *363* | *`41.024196`* | — | — |
| *`hist: parent-hybrid-fit (43062ab1)`* | *20/20* | *369* | *`39.140747`* | — | — |

- **Điểm sáng thực nghiệm:**
  - `v6 (slide)` **vượt xa `v3 (fits)` (`+6` bộ, `-2.58 m²`)**, chứng minh giả thuyết cắt giảm chi phí `cost()` từ `102 → 6` và dò ngược vào hốc lõm là đúng hướng.
  - Thắng `v4` trên 2 đề: **`set_000130.json` (`33 → 34`)** và **`set_000545.json` (`14 → 15`, lần đầu hòa `Parent hybrid-fit`!)**.
  - **Tổng hợp best-of-two (`v4` + `v6`) trên `C2` đạt `353` bộ** — cao hơn cả `Cardinal-Direct A1` (`351` bộ).
- **Quyết định:** Giữ `legacy` (`v4`) làm mặc định (`351` bộ, `45.80 m²`, bất bại `4/16/0` vs `base`) và giữ `slide` (`v6`) làm tùy chọn sạch để đa dạng hóa khi chạy nhiều luồng/seed (`worker % 2 == 0` chạy `legacy`, `worker % 2 == 1` chạy `slide`).

---

## Mốc 15 — 2026-12-20 · Hướng 1: `fast_ps_runner.py` (`--engine-mode direct-mult` + `agn_v062_verifier.dll`) — **KỶ LỤC MỚI `371` BỘ / `38.48 m²` TRÊN `C2` (`2/18/0` VS `Parent hybrid-fit`)**

- **Kiến trúc tối giản mới:**
  - `src/adagraph_nest/r07/fast_ps_runner.py` (~180 dòng, bỏ toàn bộ các lớp trung gian `v061–v063`, `team-warm`, `repair` rườm rà) + `tests/r07/test_fast_ps_runner.py` (`3 passed in 0.45s`).
  - Gọi trực tiếp `packingsolver_irregular.exe` (`dec08974`, SHA-256 `0CAA7E5DE27DEF75A54C5A9E7079B487CC1284B2FD2298B84E55CC5768DD044E`) với cờ **`--use-local-search-direct-trigonometry true --local-search-weighting-scheme multiplicative`** (trọng số GLS nhân kiểu Sparrow tích hợp sẵn trong `PackingSolver`) và kiểm định bằng **`agn_v062_verifier.dll`** (nhanh **`4.29×`** so với Python, 100% parity).
  - Đã đặt mặc định `--engine-mode` sang **`"direct-mult"`**.

### Kết quả đo trên **20 đề chính thức `C2`** (`30.0s/đề`, `seed = 306321`, `workers = 2`, `20/20 VALID` qua `verify_hybrid`)

- **Dữ liệu (ngoài Git):** `$env:TEMP\agn-khoa-build\c2_fast_ps_clean.json` (và bản so sánh chế độ `workers=4`: `c2_fast_ps_modes.json`).

| Cấu hình | Valid | Tổng bộ | Tổng WA (`m²`) | W / T / L vs `histHF` |
|---|---:|---:|---:|---:|
| `base` (`sota_solver v0.6.3` cũ) | 20/20 | 347 | `47.172753` | 0 / 4 / 16 |
| `sota_solver v4` (`sparrow+random+legacy`) | 20/20 | 351 | `45.800716` | 0 / 6 / 14 |
| `hist: cardinal-direct A1` | 20/20 | 351 | `45.028836` | — |
| `hist: parent-hybrid-fit (43062ab1)` | 20/20 | 369 | `39.140747` | — |
| **`ours: fast_ps_runner (direct-mult, dec08974)`** *(Kỷ lục mới)* | **20/20** | **371 (+2)** | **`38.481264` (-0.66)** | **2 / 18 / 0** |

- **Hai đề phá kỷ lục mới vượt `Parent hybrid-fit`:**
  - `set_000205.json`: **`19 → 20` bộ** (WA `1.955742 → 1.584992`, giảm `-0.370750 m²`).
  - `set_000592.json`: **`25 → 26` bộ** (WA `1.781690 → 1.492958`, giảm `-0.288732 m²`).
  - `18/20` đề còn lại hòa tuyệt đối với `Parent hybrid-fit`, **không thua đề nào (`2/18/0`)**.
- **Lưu ý minh bạch provenance:** Số liệu lịch sử `hist: parent-hybrid-fit` chạy bằng `PackingSolver 43062ab1` (`1d587164...`), còn `fast_ps_runner` chạy bằng bản release `dec08974` (`0CAA7E5D...`) trên máy này (`workers = 2`). Nên chạy xác minh lại cùng cặp `direct` vs `direct-mult` trên cùng máy đo chính thức và trên tập `C3` (`120s`) khi khóa nộp bài.

---

## Mốc 16 — 2026-12-20 · Phân tích dư địa `371` bộ & đột phá góc xoay `continuous` trên `set_000232.json` (`11 → 12` bộ, `-0.6045 m²`)

- **Phân tích toàn bộ `20` đề `C2` ở mốc `371` bộ (`38.48 m²`, lấp đầy TB `78.6%`, WA TB `21.4%`):**
  - Toàn bộ **`20/20` đề** đều còn `WA >= 1×` diện tích bộ (tổng trần diện tích `UB = 448`, cách `77` bộ).
  - 6 đề lấp đầy thấp nhất (còn dư lớn nhất): `set_000415` (`71.3%`), `set_000583` (`73.5%`), `set_000232` (`73.9%`), `set_000682` (`74.3%`), `set_000326` (`76.3%`), `set_000545` (`76.8%`).
- **Thử nghiệm mở khóa góc xoay trên 6 đề này** (`30.0s/đề`, `seed = 306321`, `direct-mult`, `workers = 2`, `12/12 VALID`):

| Chế độ xoay | Tổng bộ (6 đề) | Tổng WA (`m²`) | W / T / L vs `cardinal` | Điểm nổi bật |
|---|---:|---:|---:|---|
| `cardinal` (`0/90/180/270`) | 87 | `13.8435` | — | Nhanh hơn trên đề nhiều bộ (`set_000326`: `33` vs `32`, `acts=9` vs `5`) |
| **`continuous` (`0..360°`)** | **87** | **`13.4472` (`-0.3963`)** | **1 / 4 / 1** | **`set_000232.json`: `11 → 12` bộ (`WA: 2.3501 → 1.7456`, `-0.6045 m²`!)** |
| `geometry-discrete` | 86 | `14.0517` (`+0.2082`) | 0 / 5 / 1 | Kém hơn `cardinal` và `continuous` |

- **Hệ quả quan trọng:**
  - `set_000232.json = 12` bộ **phá kỷ lục của cả `Parent hybrid-fit` (`11` bộ)**, nâng tổng hợp nhất `cardinal + continuous` trên `C2` lên **`372` bộ / `37.88 m²` (`3/17/0` vs `histHF`)**.
  - Vì `continuous` chậm hơn trên đề nhiều bộ (`set_000326`: `acts=5` vs `9`), chiến lược tối ưu nhất khi được phép dùng đa luồng là **portfolio song song: 1 luồng `cardinal + direct-mult` + 1 luồng `continuous + direct-mult`**, chọn ứng viên hợp lệ tốt nhất trước deadline.

---

## Mốc 17 — 2026-12-20 · Đối chứng trực tiếp `fast_ps_runner (direct-mult)` với commit tốt nhất trên GitHub (`origin/main @ 259af99`, `ADA-DO-04 / v0.6.4`) — **KHÔNG pull code**

- **Nguồn đối chiếu (read-only qua `git show`):** `origin/main` (= `origin/research/v064-adaptive-portfolio`) @ **`259af99`** (`experiments/V064/A5/EXPERIMENT_LEDGER/results.csv`, pha `d2-components`).
- **Điều kiện cố định:** đúng **`24` đề `d2-components`**, cùng ngân sách **`30.0s/đề`**, cùng **`seed = 406421`**, `24/24 VALID` qua `verify_hybrid` (`agn_v062_verifier.dll`), `workers = 2`.
- **Dữ liệu (ngoài Git):** `$env:TEMP\agn-khoa-build\v064_d2_fast_ps.json`.

| Phiên bản | Valid | Tổng bộ (`24` đề) | Tổng WA (`m²`) | W / T / L vs `origin/main HF` | W / T / L vs `origin/main team` |
|---|---:|---:|---:|---:|---:|
| `origin/main: team-improved (Khoa v4)` | 24/24 | 477 | `54.549561` | — | — |
| `origin/main: parent-hybrid-fit (43062ab1)` | 24/24 | 500 | `47.221610` | — | — |
| **`ours: fast_ps_runner (direct-mult, dec08974)`** | **24/24** | **505 (+5)** | **`45.522145` (-1.70)** | **5 / 19 / 0** | **19 / 5 / 0** |

### 5 đề thắng trực tiếp `parent-hybrid-fit` của `origin/main @ 259af99` *(19 đề còn lại hòa tuyệt đối, 0 thua)*

| Input | `origin/main HF` | `fast_ps_runner (direct-mult)` | Chênh lệch |
|---|---:|---:|---|
| `set_000130.json` | 36 (`1.4446 m²`) | **37 (`1.2347 m²`)** | **+1 bộ (`-0.2099 m²`)** |
| `set_000147.json` | 24 (`2.2580 m²`) | **25 (`1.9771 m²`)** | **+1 bộ (`-0.2809 m²`)** |
| `set_000229.json` | 26 (`1.9685 m²`) | **27 (`1.6981 m²`)** | **+1 bộ (`-0.2704 m²`)** |
| `set_000326.json` | 33 (`2.1288 m²`) | **34 (`1.9206 m²`)** | **+1 bộ (`-0.2082 m²`)** |
| `set_000855.json` | 9 (`2.4299 m²`) | **10 (`1.6999 m²`)** | **+1 bộ (`-0.7300 m²`)** |

- **Lưu ý minh bạch provenance:** `origin/main @ 259af99` chạy `PackingSolver 43062ab1` (`1d587164...`) trên máy chuẩn của team, còn `fast_ps_runner` chạy bản release `dec08974` (`0CAA7E5D...`) + `agn_v062_verifier.dll` + `--local-search-weighting-scheme multiplicative` trên máy hiện tại. Chưa chạy lại pha `d3-integrated` (`32` đề × `120s` × 2 seed `406431/406433`).

---

## Mốc 18 — 2026-12-20 · Đối chứng trực tiếp `fast_ps_runner (direct-mult)` với `origin/main @ 259af99` trên **32 đề `D3` (`120.0s`, `seed = 406431`)**

- **Nguồn đối chiếu (read-only qua `git show`):** `origin/main` @ **`259af99`** (`experiments/V064/A5/EXPERIMENT_LEDGER/d3-results.csv`, seed `406431`).
- **Điều kiện cố định:** đúng **`32` đề `D3`**, **`120.0s/đề`**, **`seed = 406431`**, **`workers = 3`**, **`32/32 VALID`** qua `verify_hybrid` (`agn_v062_verifier.dll`).
- **Dữ liệu (ngoài Git):** `$env:TEMP\agn-khoa-build\v064_d3_406431_fast_ps.json`.

| Phiên bản | Valid | Tổng bộ (`32` đề) | Tổng WA (`m²`) | W / T / L vs `origin/main HF` | W / T / L vs `team v064` |
|---|---:|---:|---:|---:|---:|
| `origin/main: team-improved (Khoa v4)` | 32/32 | 578 | `70.507430` | — | — |
| `origin/main: parent-hybrid-fit (43062ab1)` | 32/32 | **604** | **`60.253315`** | — | — |
| **`ours: fast_ps_runner (direct-mult, dec08974)`** | **32/32** | **604 (+0)** | **`60.376651` (+0.12)** | **1 / 30 / 1** | **22 / 10 / 0** |

### 2 đề duy nhất chênh lệch *(30/32 đề hòa tuyệt đối)*

| Input | `origin/main HF` | `fast_ps_runner (direct-mult)` | Chênh lệch |
|---|---:|---:|---|
| `set_000098.json` | 29 (`1.8251 m²`) | **30 (`1.5776 m²`)** | **+1 bộ (`-0.2474 m²`)** |
| `set_000205.json` | **20 (`1.5850 m²`)** | 19 (`1.9557 m²`) | -1 bộ (`+0.3707 m²`) |

- **Tổng kết xuyên suốt cả 3 bộ đo chính thức vs bản tốt nhất GitHub (`origin/main @ 259af99`):**
  - `C2` (`20` đề, `30s`, `seed=306321`): **`371` vs `369`** (`+2` bộ, `-0.66 m²`, **`2/18/0`**)
  - `V064 D2` (`24` đề, `30s`, `seed=406421`): **`505` vs `500`** (`+5` bộ, `-1.70 m²`, **`5/19/0`**)
  - `V064 D3` (`32` đề, `120s`, `seed=406431`): **`604` vs `604`** (`+0` bộ, `+0.12 m²`, **`1/30/1`**; riêng `set_000205` đã từng đạt `20` bộ ở `C2` `30s` nên còn dư địa lên `605` khi dùng `--portfolio` / thêm seed diversity).
  - **Còn chưa chạy:** `V064 D3` seed thứ hai `406433`.
