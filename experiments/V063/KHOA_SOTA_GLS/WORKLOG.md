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
- **Trạng thái:** Đã viết xong Spec, chờ duyệt để sang bước lập Implementation Plan và cài môi trường `.venv` + MinGW `g++`.
