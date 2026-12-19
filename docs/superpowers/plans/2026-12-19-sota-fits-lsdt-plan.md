# `sota_solver v3` (`--move-mode fits`) Implementation Plan

**Goal:** Implement `--move-mode fits` (early-stop construction, FITS/LS-DT contact-line snapping, cardinal-first bias, Sparrow coordinate polish, ILS cluster disruption, cached boxes) in `sota_solver.cpp`, expose it in `sota_native.py` and `v063_hybrid.py`, test with TDD, and benchmark on the 20 official `C2` cases.

**Spec:** `docs/superpowers/specs/2026-12-19-sota-fits-lsdt-design.md`

- [ ] **Task 1 (C++20 `sota_solver.cpp`):** Add `enum class MoveMode { Legacy, Fits }`, `--move-mode legacy|fits`, cached `boxes`, early-stop construction cap, FITS contact-line move + cardinal-first + Sparrow 4-level coordinate polish, and ILS cluster disruption; add TDD tests in `tests/r07/test_sota_native.py`, compile `-O3 -std=c++20 -Wall -Wextra -Werror`, verify all pass, commit.
- [ ] **Task 2 (Python `sota_native.py` & `v063_hybrid.py`):** Expose `MOVE_MODES`, `move_mode`, `--move-mode`, and `--team-move-mode` (default `"fits"`), add TDD tests in `test_sota_native.py` and `test_v063_hybrid.py`, verify all pass, commit.
- [ ] **Task 3 (Official 20-Case `C2` Benchmark & Docs):** Run `fits + sparrow + random` (and `fits + metr + random`) on all 20 official `C2` cases (`28.75s`, `seed=306321`, `threads=1`, `100% verify_bytes`), compare against `base (347)`, `sparrow+random (350)`, `A1 (351)`, and `Parent hybrid-fit (369)`, update `WORKLOG.md` & `SO_SANH_DE_HIEU.md`, commit.
