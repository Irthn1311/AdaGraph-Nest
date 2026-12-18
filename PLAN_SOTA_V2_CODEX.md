# Kế hoạch Nâng cấp `sota_solver` lên v2 (Handoff cho Codex CLI) — Branch `feat/linux-sota-a2`

## 1. Mục tiêu
Nâng cấp lõi C++20 `src/adagraph_nest/r07/cpp/sota_solver.cpp` lên **v2** để tăng mạnh số bộ hoàn chỉnh (`n`) và tỷ lệ sử dụng vải (`utilization %`) ở **cùng ngân sách thời gian 16 giây, 4 luồng, seed 13** như đợt đo v1 (`results/linux_sota_bench/REPORT.md`: 179 bộ, 29.535 m² WA, 72.65% utilization), đồng thời giữ **100% VALID** qua cả hai lớp kiểm định độc lập (`verifier.verify_bytes` & `IsolatedVerifier`) và **0 test failed** trong `pytest tests/r07 -q`.

**Lưu ý bảo toàn bằng chứng (`AGENTS.md`)**:
- **KHÔNG ghi đè** `results/linux_sota_bench/` (kết quả lịch sử của v1).
- Lưu kết quả chạy v2 vào thư mục mới: `results/linux_sota_bench_v2/`.

---

## 2. Bốn nâng cấp thuật toán trong `src/adagraph_nest/r07/cpp/sota_solver.cpp`

### Nâng cấp 1 — Poles-First Collision & Separation Vector (`pair_penalty`)
- Tăng số lượng `poles` nội tiếp lên tối đa **6–8 hình tròn** trong `prepare()` (giữ bán kính loại trừ nhỏ hơn `0.65 * pole.radius` để phủ tốt thân mảnh rập dài/cong).
- Trong `pair_penalty(a, b)`:
  1. Lọc AABB `box_distance2(a.box(), b.box()) >= gap*gap` $\rightarrow$ trả về `0` ngay.
  2. **Kiểm tra `poles` TRƯỚC khi gọi `distance(a, b, gap)`**: Tính độ lún lớn nhất giữa các cặp `poles` (cộng `gap`): `pen = x.radius + y.radius + gap - dist(center_x, center_y)`.
  3. Nếu `pen > gap` (tức 2 hình tròn nội tiếp thực sự đè vào nhau $\Rightarrow$ chắc chắn đa giác giao nhau, $d = 0$): **trả về phạt ngay trong $O(1)$** (`square(pen) + 0.04 * aabb_intersection`) mà **không cần quét cạnh $O(v_i v_j)$**!
  4. Chỉ gọi `distance(a, b, gap)` khi `poles` chưa giao sâu (để đo chính xác phần vi phạm khe hoặc va chạm mép).
- Bổ sung hàm tính **Separation Vector** `repulsion(id)` cộng có trọng số các vectơ đẩy từ tâm/pole của các mảnh đang đè lên mảnh `id` + vectơ đẩy từ 4 tường vào trong tấm.
- Giữ nguyên `strict_check_all` dùng `distance(..., strict_gap)` chính xác 100%, không rút gọn!

### Nâng cấp 2 — Gravity / Sliding Compaction (`compact_layout`) trước khi chèn bộ mới
- Viết hàm `compact_layout(p, layout, end)`:
  - Sắp xếp các mảnh theo `box().left` tăng dần; với mỗi mảnh sạch, dùng tìm kiếm nhị phân trượt tối đa về bên trái (`-X`, giữ khe `gap` với lưới không gian) rồi cập nhật lưới.
  - Sắp xếp các mảnh theo `box().bottom` tăng dần; trượt tối đa xuống dưới (`-Y`, giữ khe `gap`).
  - Lặp 2 vòng (`left -> down -> left`) để gom toàn bộ các khe hở vụn dọc $6000\text{ mm}$ về thành một khoảng trống lớn liền mạch ở bên phải trước khi `incumbent.offer(...)` và trước khi `optimize()` thả bộ thứ $k+1$ vào!

### Nâng cấp 3 — Concavity Pocket Probing & Pairwise Anti-Parallel Motif trong Pha 1 (`Builder` & `tile`)
- **Concavity Pocket Probing trong `Builder::place()`**:
  - Khi gặp vật cản `layout[j]` tại vị trí `x`, thay vì luôn nhảy thẳng qua `layout[j].box().right + gap` (bỏ qua hõm lõm bên trong rập quần dài): nếu bề rộng mảnh đang đặt nhỏ hơn `0.65 * layout[j].box().width()`, cho phép thử bước nhảy nhỏ bên trong hộp bao cản (`x + max(10.0, width * 0.28)`) với giới hạn số bước thăm dò (ví dụ tối đa 6 bước trong hõm) trước khi nhảy ra ngoài `box.right + gap`.
- **Pairwise Anti-Parallel Motif (`0° + 180°`)**:
  - Với các loại mảnh lớn có `quantity >= 2` (hoặc 2 loại mảnh lớn nhất), thử ghép trước 1 cặp 2 mảnh đặt đối đầu xoay lệch $180^\circ$ (trượt khít theo 2 trục để diện tích hộp bao ghép nhỏ hơn nhiều tổng 2 hộp bao riêng).
  - Thêm chế độ đặt theo cặp (Motif-paired ordering) trong `tile()` và `interleave()` để một số luồng khai thác cấu trúc đối đầu đặc trưng của rập quần.

### Nâng cấp 4 — Guided Local Search + Separation Moves + Simulated Annealing trong `Repair` & `optimize`
- Trong `Repair::move(id, ...)`:
  - Luôn thử **4 bước dọc theo Separation Vector** `repulsion(id)` (với các hệ số `0.35`, `0.75`, `1.15`, `1.6`) trước các bước ngẫu nhiên.
  - Bổ sung cơ chế chấp nhận **Simulated Annealing / Late Acceptance** (khi `next_energy > current`, vẫn chấp nhận với xác suất nhỏ $e^{-(next - current)/T}$ với nhiệt độ $T$ giảm dần theo `sweep`, giúp mảnh trượt qua vật cản thoát khỏi cực trị cục bộ thay vì chỉ hill-climbing thuần).
  - Bổ sung phân rã trọng số GLS định kỳ (`weight = max(1, weight * 7 / 8)` mỗi 40 sweep) để không bị đóng băng bởi các điểm kẹt cũ.
- Trong `optimize()`:
  - Trước khi chèn bộ thứ $k = b + 1$ vào `source`, chạy `compact_layout` để tối đa hóa vùng trống bên phải.
  - Tăng giới hạn vòng lặp lên `sweep < 900` và `stagnant < 22` (tận dụng tốc độ mới của Poles-first).
  - Khi `incumbent.kits` tăng ở bất kỳ luồng nào, các luồng khác lập tức nhận biết (`incumbent.kits >= k`) và chuyển sang mục tiêu `k + 1` mới.

---

## 3. Kiểm thử & Benchmark đối chiếu bắt buộc
1. Biên dịch sạch `sota_solver.cpp` và chạy toàn bộ bộ test:
   `.venv/bin/python -m pytest tests/r07 -q` $\rightarrow$ yêu cầu **0 failed**.
2. Chạy benchmark v2 với **đúng 12 ca, đúng ngân sách 16 giây, 4 luồng, seed 13** như bản v1 (không chạy lại D0 để tiết kiệm thời gian, hoặc giữ đối chiếu từ `results/linux_sota_bench/summary.json`):
   ```bash
   .venv/bin/python scripts/r07/run_dataset_bench.py --dataset-dir ../dataset/train --cases 12 --seconds 16 --threads 4 --seed 13 --out-dir results/linux_sota_bench_v2
   ```
3. Kiểm tra 100% 12/12 ca đều đạt `VALID / VALID` và `deadline_met == True`.
4. Tạo file báo cáo đối chiếu `results/linux_sota_bench_v2/COMPARE_V1_V2.md` so sánh ghép cặp từng ca giữa:
   - **D0 (repo gốc)** từ `results/linux_sota_bench/summary.json`
   - **`sota_native v1`** từ `results/linux_sota_bench/summary.json`
   - **`sota_native v2`** từ `results/linux_sota_bench_v2/summary.json`
   kèm tổng số bộ (`n`), tổng `WA (m²)`, tỷ lệ sử dụng vải trung bình (`%`), số ca thắng/hòa/thua giữa v2 và v1, và đối chiếu tham khảo với mốc `v0.6.1 Cardinal-Direct` (`77.16%` tại 120s).
