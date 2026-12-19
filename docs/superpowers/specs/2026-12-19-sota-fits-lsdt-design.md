# Design Spec: `sota_solver v3` — FITS/LS-DT Contact-Line Move, Sparrow Polish & Cluster Disruption

- **Nhánh:** `feature/khoa-work`
- **Ngày tạo:** 2026-12-19
- **Mục tiêu:** Thu hẹp khoảng cách **19 bộ** trên 20 đề `C2` chính thức giữa `sota_solver` (`350 bộ / 46.32 m²`) và `Parent hybrid-fit` (`369 bộ / 39.14 m²`), ưu tiên **giảm tối đa diện tích vải dư (WA)** trong ngân sách cho phép.
- **Tương thích ngược:** Toàn bộ cơ chế mới được đặt dưới cờ opt-in `--move-mode fits` (mặc định `--move-mode legacy` giữ nguyên hành vi cũ).

## 1. Bốn đòn bẩy thiết kế (có dẫn chiếu lý thuyết & dữ liệu)

1. **Dừng sớm pha dựng tham lam (Early-Stop Construction Cap):**
   - Trong chế độ `fits`, pha dựng lạnh `tile/interleave` bị giới hạn tối đa `min(2.5s, search_seconds * 0.12)` và dừng sớm sau 3 mode liên tiếp không tăng `incumbent.kits` (thay vì đốt cứng 38% thời gian như bản cũ). Trả lại ~88%–91% thời gian cho `optimize()` (`Repair`).
2. **FITS / LS-DT Contact-Line Snapping + Cardinal-First + Sparrow Polish (`Repair::move`):**
   - **Contact-Line Snapping (Umetani FITS `METR 2008-22` §6.2 & PackingSolver `LS-DT`):** Với mảnh `id` đang va chạm, lấy tối đa 6 lân cận gần nhất từ `grid` để sinh trực tiếp tọa độ tiếp xúc chính xác theo 2 trục (`neighbor.right + gap`, `neighbor.left - w - gap`, `neighbor.top + gap`, `neighbor.bottom - h - gap`, cộng 4 biên tấm). Kiểm tra nhanh ở góc hiện tại và góc Cardinal `{0, 90, 180, 270}` (`piece.angles[0..min(4, size)-1]`).
   - **Cardinal-First Orientation Bias (bằng chứng A1 `+23` bộ):** Trong pha lấy mẫu mở rộng, ưu tiên 4 góc Cardinal (75% lượt thử xoay) và giữ 25% cho toàn bộ `piece.angles` (cạnh trội / chiều cao tối thiểu) để không mất khả năng xoay lẻ.
   - **Sparrow Coordinate Polish (`arXiv:2509.13329v1` Alg. 7):** Nếu sau bước nhảy tiếp xúc + lấy mẫu mà `0 < score < current` (đã giảm chồng lấn nhưng chưa sạch hẳn), chạy tối đa 4 vòng tinh chỉnh trục `±x, ±y` với bước thu nhỏ `6.0 → 2.0 → 0.6 → 0.15 mm` (dừng ngay khi `score == 0`).
3. **ILS Cluster Disruption (PackingSolver ILS + Sparrow Exploration):**
   - Khi `stagnant >= 18` trong `optimize()`, thay vì bỏ sạch layout gần khả thi, lưu `best_near_layout` (tổng phạt va chạm thấp nhất), thực hiện tối đa 4 lần **phá cụm nghẽn** (chọn 3–6 mảnh thuộc cụm va chạm nặng nhất + 1–2 blocker lân cận, dịch/đặt lại cục bộ bằng bước tiếp xúc & ngẫu nhiên, giảm nhẹ trọng số GLS `* 0.85`), rồi tiếp tục tách trước khi restart lạnh.
4. **Tối ưu vòng lặp nóng `Repair`:**
   - Lưu cache `std::vector<Box> boxes` trong `Repair` (chỉ cập nhật ở `update()` và `append()`), giảm chi phí tính lại `box()` trong mọi truy vấn `cost()` và `repulsion()`.

## 2. Giao diện CLI & Python
- **`sota_solver.cpp`:** Thêm `--move-mode legacy|fits` (mặc định `legacy`).
- **`sota_native.py`:** Thêm `MOVE_MODES = ("legacy", "fits")`, tham số `move_mode="legacy"` trong `run_proposal` và `search`, cờ CLI `--move-mode`.
- **`v063_hybrid.py`:** Thêm `--team-move-mode` (mặc định `"fits"`), truyền xuống `sota_native.run_proposal(...)`.

## 3. Tiêu chí nghiệm thu
- Biên dịch `-O3 -std=c++20 -Wall -Wextra -Werror` 0 cảnh báo.
- Toàn bộ unit & integration tests trong `test_sota_native.py` và `test_v063_hybrid.py` PASS 100%.
- Đo đối chứng trực tiếp trên **20 đề `C2` chính thức** (`28.75s`, `seed = 306321`, `threads = 1`, `100% verify_bytes == VALID`), ghi đủ số liệu thắng/hòa/thua vào `WORKLOG.md` và `SO_SANH_DE_HIEU.md`.
