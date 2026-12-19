# C++20 `sota_solver` GLS (`METR`/`Sparrow`), Smart Swap, Warm-Start & `hybrid-fit` Admission Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the team's self-contained C++20 solver (`sota_solver.cpp`), its Windows Job adapter (`sota_native.py`), and `v063_hybrid.py` with paper-backed GLS (`METR` & `Sparrow`), `Smart Swap`, verified warm-start (`--seed-layout`), and `hybrid-fit` verifier admission, with full TDD coverage and `.md` worklog evidence.

**Architecture:** All new capabilities are strictly opt-in flags preserving byte/behavior backward compatibility with existing `team-native`. C++20 `sota_solver.cpp` owns fast overlap-minimization (`unordered_map<uint64_t, double>` GLS weights, blocker/large-piece swap, optional seed loading with strict `k > seed_kits` improvement gate). Python `sota_native.py` handles R0.7 canonical-to-local rigid pose extraction (Procrustes round-trip $\le 10^{-6}\text{ mm}$), bounded Windows Job execution, and optional `v063_verify_worker` (`hybrid` / `hybrid-fit`) admission. `v063_hybrid.py` exposes `team-warm` as an opt-in stagnation-escape operator feeding verified parent incumbent bytes to `sota_native`.

**Tech Stack:** Python 3.13 (`.venv`, `pytest`, `shapely>=2,<3`, `numpy`), C++20 (`g++` MinGW-w64 UCRT x86-64, `-O3 -std=c++20 -pthread -static`), Windows Job Objects (`adagraph_nest.r07.runner`).

**Spec:** `docs/superpowers/specs/2026-12-19-sota-gls-warm-design.md`

## Global Constraints

- Stay on branch `feature/khoa-work`; never touch `main` or `experiments/V063/A3-A4/` historical ledgers.
- Never commit `.venv/`, compiled `.exe`/`.dll` binaries, or raw contest datasets.
- Preserve R0.7 exact-byte verification (`verify_bytes` / `v063_verify_worker`); never credit unverified native output.
- Default flags (`--gls-mode legacy`, `--swap-mode random`, `--verifier reference`, no `--seed-layout`) must preserve existing `team-native` behavior.
- Every task appends exact commands, test counts (pass/skip/fail), and findings to `experiments/V063/KHOA_SOTA_GLS/WORKLOG.md`.

## Review Focus

- **Non-zero polygon anchor (`vertices[0] != (0, 0)`) in `--seed-layout`**: Converting R0.7 submitted polygon vertices back to `sota_solver`'s local frame (`vertices[0]` shifted to `(0, 0)`) must preserve exact rigid rotation and world anchor within $10^{-6}\text{ mm}$; tested in Task 3.
- **No false gain when warm seed already equals `--max-k` or cannot improve**: `sota_solver` must emit `{"n":0,"poses":[]}` (not echo `seed_kits`) so parent keeps its original verified bytes unchanged; tested in Task 2 and Task 3.
- **Seed layout valid at R0.7 `1.000 mm` gap (below `sota_solver`'s `strict_gap = 1.001 mm`)**: Warm seed loader must accept valid $k$-kit layouts into `Repair` without rejecting them at `1.001 mm`, while still enforcing `strict_check_all(..., 1.001)` on newly produced `k+1` proposals; tested in Task 2.
- **Degenerate / zero `e_max` in `metr` and `sparrow` GLS updates**: When `conflicts` is empty or `e_max == 0`, `update_gls_weights` must not divide by zero or produce `NaN`/`Inf` weights; tested in Task 2.
- **Hybrid verifier cleanup failure or missing DLL**: When `verifier != "reference"` in `sota_native.py`, missing `native_library` must raise `ValueError` upfront and `cleanup_confirmed=False` must return `SearchResult(empty_output(), 0, None, False)`; tested in Task 4.

---

### Task 1: Environment Setup (`.venv` Python 3.13 + MinGW-w64 `g++`) & Baseline Verification

**Files:**
- Modify: `experiments/V063/KHOA_SOTA_GLS/WORKLOG.md`

**Interfaces:**
- Produces: local `.venv/Scripts/python.exe` (Python 3.13 with `adagraph-nest[test]` + `numpy`), local `g++` (C++20 compiler), local untracked build `artifacts_local/sota_solver.exe` (or `tmp` outside git).

- [ ] **Step 1: Create `.venv` with Python 3.13 and install dependencies**

Run:
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[test]" numpy
```
Expected: exit code 0; `.\.venv\Scripts\python.exe --version` prints `Python 3.13.*`.

- [ ] **Step 2: Run existing `test_sota_native.py` and `test_v063_hybrid.py` as baseline**

Run:
```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/r07/test_sota_native.py tests/r07/test_v063_hybrid.py
```
Expected: all non-native tests PASS; `test_team_native_binary_and_windows_job_wrapper` SKIPPED (no binary yet).

- [ ] **Step 3: Install MinGW-w64 UCRT GCC (`g++` C++20) via `winget`**

Run:
```powershell
winget install --id BrechtSanders.WinLibs.POSIX.UCRT --accept-package-agreements --accept-source-agreements
```
Verify `g++ --version` (from installed WinLibs bin path) prints GCC 13+ / 14+ with C++20 support.

- [ ] **Step 4: Compile baseline `sota_solver.cpp` to untracked temp path and run native test**

Run:
```powershell
$buildDir = "$env:TEMP\agn-khoa-build"
New-Item -ItemType Directory -Force $buildDir | Out-Null
& $gxx -O3 -std=c++20 -pthread -static src/adagraph_nest/r07/cpp/sota_solver.cpp -o "$buildDir\sota_solver_base.exe"
$env:AGN_TEAM_NATIVE_EXE = "$buildDir\sota_solver_base.exe"
.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py
```
Expected: `5 passed` (including `test_team_native_binary_and_windows_job_wrapper`).

- [ ] **Step 5: Record exact environment versions, compiler hash, and baseline test output in `experiments/V063/KHOA_SOTA_GLS/WORKLOG.md` and commit**

```powershell
git add experiments/V063/KHOA_SOTA_GLS/WORKLOG.md
git commit -m "docs(worklog): record Python 3.13, MinGW g++, and baseline sota_solver verification"
```

---

### Task 2: C++20 `sota_solver.cpp` — GLS (`legacy`/`metr`/`sparrow`), `Smart Swap`, and `--seed-layout`

**Files:**
- Modify: `src/adagraph_nest/r07/cpp/sota_solver.cpp`
- Test: `tests/r07/test_sota_native.py`

**Interfaces:**
- Produces CLI options on `sota_solver.exe`:
  - `--gls-mode legacy|metr|sparrow` (default `legacy`)
  - `--swap-mode random|smart` (default `random`)
  - `--seed-layout PATH` (default empty; JSON `{"n": int, "poses": [{"type_index", "x", "y", "theta"}]}`)

- [ ] **Step 1: Write failing native tests in `tests/r07/test_sota_native.py`**

Add tests (skipped only when `AGN_TEAM_NATIVE_EXE` is unset):
- `test_native_gls_and_smart_swap_modes`: runs binary with `--gls-mode metr`, `--gls-mode sparrow`, and `--gls-mode sparrow --swap-mode smart` on `SOURCE` (`--seconds 2 --seed 13 --threads 1 --max-k 3`), asserts valid JSON with `n == 3` and `verify_bytes` returns `VALID`.
- `test_native_seed_layout_advances_and_blocks_echo`: writes a verified `n=1` `seed.json` (with non-zero polygon anchor & rotation), runs with `--seed-layout seed.json --max-k 3` and asserts `n >= 2` (`verify_bytes` `VALID`); then runs with `--seed-layout seed.json --max-k 1` and asserts `n == 0` (no echo of seed).
- `test_native_seed_layout_accepts_tight_1mm_seed`: builds a `seed.json` where two copies are separated by exactly `1.0002 mm` (valid R0.7, below `strict_gap = 1.001`), runs `--seed-layout seed.json --max-k 2`, asserts exit code 0 and `n == 2` (`verify_bytes` `VALID`).

- [ ] **Step 2: Run new tests against baseline binary to verify they fail**

Run:
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py -k "gls or seed_layout"
```
Expected: FAIL (`unknown option --gls-mode` / `--seed-layout`).

- [ ] **Step 3: Implement GLS modes, `Smart Swap`, and `--seed-layout` in `src/adagraph_nest/r07/cpp/sota_solver.cpp`**

Implementation details pinned by Spec:
1. Add `enum class GlsMode { Legacy, Metr, Sparrow };` and `enum class SwapMode { Random, Smart };` plus `struct SearchOptions { GlsMode gls = GlsMode::Legacy; SwapMode swap = SwapMode::Random; };`.
2. In `Incumbent`: add `int seed_kits = 0;` and `void seed(int k, Layout initial)` which stores `best = std::move(initial)`, `kits = k`, `seed_kits = k`, `best_span = max_right` without requiring `strict_check_all` and without writing checkpoint; in `offer(k, layout)` require `k > seed_kits` (and `k >= kits`, `strict_check_all`); in `emit()`, if `kits <= seed_kits` emit `{"n":0,"poses":[]}`.
3. Add `Layout read_seed_layout(const Problem& p, const std::string& path, int& seed_kits)` with 8 MiB file limit, exact `n * p.kit_size` count check, valid `type_index`, finite `(x, y, theta)`, `theta == 0` for disks, and catalog angle matching (`< 1e-9 rad`) with `rotate(piece, wrap(theta))` fallback.
4. In `Repair`:
   - Replace `std::map<std::pair<int,int>, int> weights` with `std::unordered_map<std::uint64_t, double> weights` keyed by `pair_key(a, b) = (uint64_t(std::min(a,b)) << 32) | uint64_t(std::max(a,b))`.
   - Precompute `std::vector<int> area_order` (piece indices sorted by descending `p.pieces[layout[i].type].area`).
   - Add `void update_gls_weights(const std::vector<int>& conflicts)`:
     - `Legacy`: preserve `+1.0` increment per active pair.
     - `Metr`: compute `e_max` over active pairs; if `e_max > 0`, `w = std::min(64.0, w + penalty / e_max)`.
     - `Sparrow`: compute `e_max` and active pair set; for active pairs `w = std::min(64.0, w * (1.0 + 0.5 * penalty / e_max))`; for existing keys in `weights` NOT in active set, `w = std::max(1.0, 0.90 * w)` and erase if `w <= 1.0 + 1e-6`.
   - Update `decay_weights()`: `Legacy` keeps `* 0.875`, `Metr` uses `* 0.95`, `Sparrow` decays clean pairs in `update_gls_weights`.
   - In `move(...)` swap branch: when `options.swap == SwapMode::Smart`, 50% of the time pick a direct colliding blocker from `grid.query(layout[id].box(), gap, ...)` (where `pair_penalty > 0`); otherwise pick from top 35% of `area_order` or a piece whose area ratio is in `[0.4, 2.5]`. Also test `0` / `90 deg` swap orientation if aspect ratios differ and piece is polygonal.
5. In `main`: parse `--gls-mode`, `--swap-mode`, `--seed-layout`. When `--seed-layout` is provided, load seed into `incumbent.seed(seed_k, seed_layout)` and skip cold `tile`/`interleave` construction so workers go directly into `optimize(...)` for `seed_k + 1`.

- [ ] **Step 4: Recompile `sota_solver.exe` with `-Wall -Wextra -Werror` and run all tests**

Run:
```powershell
& $gxx -O3 -std=c++20 -Wall -Wextra -Werror -pthread -static src/adagraph_nest/r07/cpp/sota_solver.cpp -o "$buildDir\sota_solver.exe"
$env:AGN_TEAM_NATIVE_EXE = "$buildDir\sota_solver.exe"
.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py
```
Expected: ALL tests in `test_sota_native.py` PASS (zero compiler warnings).

- [ ] **Step 5: Update `WORKLOG.md` and commit**

```powershell
git add src/adagraph_nest/r07/cpp/sota_solver.cpp tests/r07/test_sota_native.py experiments/V063/KHOA_SOTA_GLS/WORKLOG.md
git commit -m "feat(sota_solver): add METR/Sparrow GLS, smart swap, and --seed-layout warm-start"
```

---

### Task 3: Python `sota_native.py` — R0.7 Seed Extraction (`seed_raw`) & CLI Flags (`--gls-mode`, `--swap-mode`, `--seed-output`)

**Files:**
- Modify: `src/adagraph_nest/r07/sota_native.py`
- Test: `tests/r07/test_sota_native.py`

**Interfaces:**
- Produces in `adagraph_nest.r07.sota_native`:
  - `ProposalResult(raw: bytes | None, n: int, outcome: str, receipt_path: Path, cleanup_confirmed: bool)`
  - `extract_seed_layout(problem: Problem, raw: bytes) -> bytes` (returns UTF-8 JSON `{"n": int, "poses": [...]}` with Procrustes rigid fit and round-trip residual $\le 10^{-6}\text{ mm}$; raises `ContractError` on mismatch or empty layout).
  - `run_proposal(problem_path, *, backend_path, work_dir, seed, deadline, threads=1, memory_bytes=MEMORY_BYTES, gls_mode="legacy", swap_mode="random", seed_raw=None, max_k=None) -> ProposalResult` (runs only the C++20 native Job and serializes the R0.7 candidate bytes without running a verifier, so `v063_hybrid.py` can admit once via parent without double verification).
  - `search(problem_path, *, backend_path, work_dir, seed, deadline, threads=1, memory_bytes=MEMORY_BYTES, gls_mode="legacy", swap_mode="random", seed_raw=None, verifier="reference", native_library=None, max_k=None) -> SearchResult`

- [ ] **Step 1: Write failing unit tests in `tests/r07/test_sota_native.py`**

Add tests:
- `test_extract_seed_layout_roundtrip_nonconvex_and_circle`: constructs rotated non-convex polygon (`vertices[0] = (73, 15)`) + circle R0.7 JSON via `serialize`, calls `sota_native.extract_seed_layout(problem, raw)`, asserts `n == 1`, exact circle center & `theta == 0.0`, and re-serializing extracted `Pose`s matches submitted vertices within `1e-6 mm`.
- `test_extract_seed_layout_rejects_reflected_or_empty`: asserts `ContractError` on `empty_output()` and on a mirrored polygon.
- `test_search_passes_gls_swap_and_seed_flags`: monkeypatches `run_invocation`, verifies `argv` contains `--gls-mode sparrow`, `--swap-mode smart`, `--seed-layout seed.json`, and `seed.json` exists in `cwd`.

- [ ] **Step 2: Run new tests to verify they fail**

Run:
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py -k "extract_seed or passes_gls"
```
Expected: FAIL (`AttributeError: module 'sota_native' has no attribute 'extract_seed_layout'`).

- [ ] **Step 3: Implement `extract_seed_layout` and new `search`/`main` flags in `src/adagraph_nest/r07/sota_native.py`**

- Use `parse_output(problem, raw)` and 2D Procrustes covariance (`u = sum(dx*sx + dy*sy)`, `v = sum(dx*sy - dy*sx)`, `theta = atan2(v, u) % tau`) centered on vertex means to recover `(anchor_x, anchor_y, theta)` for `piece.vertices[0]` (and `(center_x, center_y, 0.0)` for disks), then verify max vertex residual $\le 10^{-6}\text{ mm}$ before encoding JSON.
- Validate `gls_mode in ("legacy", "metr", "sparrow")`, `swap_mode in ("random", "smart")`, and optional `max_k`.
- When `seed_raw is not None`, write `seed.json` into `work` and pass `--seed-layout seed.json`; enforce admitted `token.n > seed_n` when `seed_raw` was supplied.

- [ ] **Step 4: Run `tests/r07/test_sota_native.py`**

Run:
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py
```
Expected: ALL PASS.

- [ ] **Step 5: Update `WORKLOG.md` and commit**

```powershell
git add src/adagraph_nest/r07/sota_native.py tests/r07/test_sota_native.py experiments/V063/KHOA_SOTA_GLS/WORKLOG.md
git commit -m "feat(sota_native): add R0.7 seed extraction and GLS/swap CLI options"
```

---

### Task 4: `sota_native.py` — `hybrid` / `hybrid-fit` Verifier Integration

**Files:**
- Modify: `src/adagraph_nest/r07/sota_native.py`
- Test: `tests/r07/test_sota_native.py`

**Interfaces:**
- Consumes: `adagraph_nest.r07.v063_verify_worker` (`--variant hybrid|hybrid-fit --native-library PATH --native-library-sha256 SHA`).
- Produces: `--verifier reference|hybrid|hybrid-fit` and `--native-library PATH` on `sota_native.main` and `sota_native.search`.

- [ ] **Step 1: Write failing tests in `tests/r07/test_sota_native.py`**

Add tests:
- `test_search_rejects_hybrid_verifier_without_library`: asserts `ValueError` when `verifier="hybrid-fit"` and `native_library=None`.
- `test_search_uses_v063_verify_worker_for_hybrid_fit`: monkeypatches `run_invocation` to simulate native exit + valid `token.json` from `v063_verify_worker`, asserts second `run_invocation` call invokes `v063_verify_worker` with `--variant hybrid-fit` and returns `result.n == 1`.
- `test_search_hybrid_verifier_unconfirmed_cleanup_fails_closed`: monkeypatches verifier job to return `cleanup_confirmed=False`, asserts `result.raw == empty_output()` and `not result.cleanup_confirmed`.

- [ ] **Step 2: Run new tests to verify they fail**

Run:
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py -k "hybrid"
```
Expected: FAIL.

- [ ] **Step 3: Implement `hybrid` / `hybrid-fit` admission path in `src/adagraph_nest/r07/sota_native.py`**

- Validate `verifier in ("reference", "hybrid", "hybrid-fit")` and require existing `native_library` file when `verifier != "reference"`.
- When `verifier != "reference"`, cap `reserve_cap` to `4.0` (instead of `8.0`/`16.0`) and invoke `v063_verify_worker` via `run_invocation` with `--variant`, `--native-library`, `--native-library-sha256`, reading and verifying `token.json` with `_read_token` and checking `cleanup_confirmed`.

- [ ] **Step 4: Run `tests/r07/test_sota_native.py` and `tests/r07/test_v063_verify_worker.py`**

Run:
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_sota_native.py tests/r07/test_v063_verify_worker.py
```
Expected: ALL PASS.

- [ ] **Step 5: Update `WORKLOG.md` and commit**

```powershell
git add src/adagraph_nest/r07/sota_native.py tests/r07/test_sota_native.py experiments/V063/KHOA_SOTA_GLS/WORKLOG.md
git commit -m "feat(sota_native): integrate opt-in v063 hybrid/hybrid-fit verifier admission"
```

---

### Task 5: Opt-in `team-warm` Stagnation Operator in `v063_hybrid.py`

**Files:**
- Modify: `src/adagraph_nest/r07/v063_hybrid.py`
- Test: `tests/r07/test_v063_hybrid.py`

**Interfaces:**
- Consumes: `sota_native.run_proposal(...)` (Task 3) and `self.direct.admit(...)` (existing parent admission, including `hybrid-fit`, with zero double verification).
- Produces:
  - `"team-warm"` in `WARM_OPERATORS` / `OPERATORS` of `v063_hybrid.py` (dispatched via `Session._team_warm`).
  - Optional CLI args: `--team-backend-path PATH`, `--team-gls-mode legacy|metr|sparrow`, `--team-swap-mode random|smart`.

- [ ] **Step 1: Write failing tests in `tests/r07/test_v063_hybrid.py`**

Add tests:
- `test_choose_operator_supports_team_warm`: calls `choose_operator("stagnation-warm", ..., warm_operator="team-warm")` and asserts `"team-warm"` is selected after `miss_trigger` and `time_trigger`.
- `test_session_dispatch_team_warm_admits_via_parent`: monkeypatches `sota_native.run_proposal` to return a valid `k+1` `ProposalResult`, asserts `Session.dispatch("team-warm", ...)` calls `self.direct.admit(...)` once and returns a verified `Action` with `n == target`.
- `test_main_requires_team_backend_for_team_warm`: asserts CLI parser error when `--warm-operator team-warm` is passed without `--team-backend-path`.

- [ ] **Step 2: Run new tests to verify they fail**

Run:
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_v063_hybrid.py -k "team_warm"
```
Expected: FAIL.

- [ ] **Step 3: Implement `team-warm` dispatch in `src/adagraph_nest/r07/v063_hybrid.py`**

- Add `"team-warm"` to `WARM_OPERATORS` (so `OPERATORS` includes it).
- Add `--team-backend-path`, `--team-gls-mode` (default `"sparrow"`), `--team-swap-mode` (default `"smart"`) to `main()`.
- Require `--team-backend-path` (instead of `--warm-backend`) when `warm_operator == "team-warm"` or `operator == "team-warm"`.
- Add `Session._team_warm(self, target, seed, cutoff, incumbent, action_id)` reserving admission time, calling `sota_native.run_proposal(..., seed_raw=incumbent.raw, max_k=target, gls_mode=..., swap_mode=...)`, and admitting `proposal.raw` once via `self.direct.admit(proposal.raw, target, cutoff, ...)`.

- [ ] **Step 4: Run `tests/r07/test_v063_hybrid.py` and `tests/r07/test_sota_native.py`**

Run:
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/r07/test_v063_hybrid.py tests/r07/test_sota_native.py
```
Expected: ALL PASS.

- [ ] **Step 5: Update `WORKLOG.md` and commit**

```powershell
git add src/adagraph_nest/r07/v063_hybrid.py tests/r07/test_v063_hybrid.py experiments/V063/KHOA_SOTA_GLS/WORKLOG.md
git commit -m "feat(v063_hybrid): add opt-in team-warm stagnation operator"
```

---

### Task 6: Full Regression Suite, Controlled Paired Ablation & Complete `WORKLOG.md` Report

**Files:**
- Modify: `experiments/V063/KHOA_SOTA_GLS/WORKLOG.md`

**Interfaces:**
- Produces: full pytest verification summary + paired ablation table (`legacy+random` vs `metr+random` vs `sparrow+random` vs `sparrow+smart` + warm-start) on synthetic/multi-shape fixtures (including non-convex L/U shapes + disks) recorded in `WORKLOG.md`.

- [ ] **Step 1: Run full maintained test suite**

Run:
```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/r07
```
Expected: zero failures; record exact `passed / skipped` counts.

- [ ] **Step 2: Run controlled paired ablation comparing `legacy+random`, `metr+random`, `sparrow+random`, `sparrow+smart`, and `--seed-layout` warm-start**

Build a reproducible synthetic stress panel (e.g. tight concave L/U-bracket + mixed disk kits, fixed seeds `7, 19, 43`, `threads=1`, equal wall budget), verify every output through `verify_bytes`, and record kits, WA (`m²`), valid rate, and runtime in `WORKLOG.md`.

- [ ] **Step 3: Finalize `experiments/V063/KHOA_SOTA_GLS/WORKLOG.md` and commit**

```powershell
git add experiments/V063/KHOA_SOTA_GLS/WORKLOG.md
git commit -m "docs(worklog): record full test suite and paired GLS/swap/warm ablation results"
```
