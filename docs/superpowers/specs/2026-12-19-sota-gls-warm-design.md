# Design Spec: Nâng cấp C++20 `sota_solver` — GLS (`METR` / `Sparrow`), Smart Swap, Warm-Start & `hybrid-fit` Admission

- **Nhánh làm việc:** `feature/khoa-work` (tách từ `origin/research/v063-geometry-hybrid-search` @ `dfe1adf`)
- **Ngày tạo:** 2026-12-19
- **Mục tiêu:** Nâng cấp solver C++20 tự viết của nhóm (`src/adagraph_nest/r07/cpp/sota_solver.cpp` và `src/adagraph_nest/r07/sota_native.py`) để:
  1. Phá thế đứng im cục bộ bằng các cơ chế tối ưu chồng lấn có cơ sở từ các bài báo chuẩn mực (**Umetani et al. / METR 2008-22** và **Sparrow / Gardeyn et al. `arXiv:2509.13329v1`**).
  2. Cho phép **warm-start từ incumbent $k$ bộ đã xác minh** (`--seed-layout`) để vừa chạy độc lập mạnh hơn, vừa làm operator thoát stagnation ở mức `k+1` trong hệ điều phối `v063_hybrid.py`.
  3. Giảm thời gian kiểm định cuối nhờ nối tùy chọn vào `v063_verify_worker` (`hybrid` / `hybrid-fit`, nhanh hơn 6,34× so với Python reference).
  4. Bảo toàn 100% hợp đồng kiểm định R0.7 (`agn.r07.v1`) và tương thích ngược hoàn toàn với bản `team-native` hiện có để đo đối chứng ghép cặp công bằng.

---

## 1. Căn cứ thực nghiệm & cơ sở tài liệu khoa học

### 1.1 Bằng chứng hiện có trong dự án
- Ở vòng `C2` (30 giây, 20 đề, 1 luồng, `experiments/V063/A3-A4/COMPONENT_ABLATION.md`):
  - `team-native` (`sota_solver.cpp` v2 hiện tại) đạt **349 bộ / WA 46,273495 m²**, chỉ kém `Cardinal-Direct A1` (351 bộ / 45,028836 m²) 2 bộ.
  - Tuy nhiên `sota_native.py` vẫn dùng Python reference verifier (`IsolatedVerifier`) với dự trữ cuối 8–16 giây, chỉ xuất 1 nghiệm cuối và không hỗ trợ nhận nguồn warm-start.
- Ở vòng `B2` (120 giây, 24 đề, `experiments/V063/A3-A4/BOTTLENECK_UPDATE.md`):
  - `Cardinal-Direct A1` có **15/24 đề đứng im $\ge 60$ giây** và **9/24 đề đứng im $\ge 90$ giây** sau nghiệm tốt nhất, trong khi trung vị khoảng cách tới cận trên chứng nhận $U$ còn **4 bộ** (nhóm `Q1/cao`: **9 bộ**).

### 1.2 Cơ chế chuyển giao từ các bài báo chuẩn mực
1. **Umetani, Yagiura, Imahori, Imamichi, Nonobe, Ibaraki (2009)** — *ITOR 16, 661–683* / **METR 2008-22 §6.3**:
   - Thay vì tăng trọng số nguyên cố định `+1` (`sota_solver.cpp:999`), dùng luật **GLS cộng chuẩn hóa theo độ chồng lấn lớn nhất**:
     $$w_{ij} \leftarrow w_{ij} + \frac{e_{ij}}{e_{\max}}$$
     với $e_{ij} = \text{pair\_penalty}(i, j) > 0$ và $e_{\max} = \max_{(u,v)} e_{uv}$ trên trạng thái hiện tại. Các cặp đè lấn nặng nhất sẽ bị phạt mạnh hơn nhiều so với các cặp chạm nhẹ biên.
2. **Sparrow — Gardeyn, Vanden Berghe, Wauters (`arXiv:2509.13329v1` §8.1 & §9.1)**:
   - **GLS nhân + giảm dần có chọn lọc (§8.1):** Với cặp đang va chạm ($e_{ij} > 0$), nhân trọng số theo hàm tăng tuyến tính của tỷ lệ $e_{ij} / e_{\max}$:
     $$w_{ij} \leftarrow \min\!\left(w_{\max},\; w_{ij} \cdot \left(1 + \alpha \cdot \frac{e_{ij}}{e_{\max}}\right)\right)$$
     (mặc định $\alpha = 0.5$, $w_{\max} = 64.0$). Với các cặp **đã tách sạch** ($e_{ij} = 0$ nhưng đang có $w_{ij} > 1.0$), nhân hệ số giảm dần $w_{ij} \leftarrow \max(1.0,\; \gamma \cdot w_{ij})$ (mặc định $\gamma = 0.90$, xóa khỏi bảng khi $w_{ij} \le 1.0 + 10^{-6}$).
   - **Smart Swap / Hoán đổi mảnh lớn & blocker (§9.1):** Thay vì chọn `other = rng() % layout.size()` hoàn toàn ngẫu nhiên (`sota_solver.cpp:1115`), ưu tiên chọn đối tác hoán đổi từ:
     - Nhóm **blocker trực tiếp** đang va chạm với mảnh `id` (từ `grid.query`), hoặc
     - Nhóm **mảnh lớn / diện tích tương đương** (tỷ lệ diện tích trong $[0.4, 2.5]$ hoặc thuộc top 35% diện tích lớn nhất trên tấm).
3. **Costa, Gomes, Oliveira (2009, EJOR 192(1), 29–40)** & **Jagua-rs (`arXiv:2508.08341v2`)**:
   - Giữ nguyên bộ khởi tạo `prepare_motifs` / `tile` / `interleave` và đĩa nội tiếp `PoleContact` sẵn có trong `sota_solver.cpp`. Khi được cấp `--seed-layout` ($k$ bộ hợp lệ), bỏ qua pha dựng lạnh từ 0 để tập trung 100% thời gian vào nén dải + chèn bộ $k+1$ + tách chồng lấn GLS/Swap.

---

## 2. Kiến trúc & Giao diện chi tiết

### 2.1 Giao diện CLI mở rộng của `sota_solver.cpp`
Tất cả cờ mới đều là **tùy chọn (opt-in)**; nếu không truyền, hành vi giữ tương thích ngược hoàn toàn với bản hiện tại:

```text
sota_solver input.json --seconds N --seed N
  [--threads N]
  [--max-k N]
  [--checkpoint PATH]
  [--gls-mode legacy|metr|sparrow]        (mặc định: legacy)
  [--swap-mode random|smart]              (mặc định: random)
  [--seed-layout PATH]                    (mặc định: rỗng — chạy lạnh)
```

#### Định dạng JSON của `--seed-layout PATH`
Dùng đúng schema nội bộ mà `sota_solver.cpp` đã xuất ở `write_layout()`:
```json
{
  "n": 12,
  "poses": [
    {"type_index": 0, "x": 100.5, "y": 200.25, "theta": 1.570796326795}
  ]
}
```
- **Quy tắc nhập seed an toàn (Fail-Closed):**
  1. Đọc file có giới hạn dung lượng $\le 8\text{ MiB}$.
  2. Kiểm tra `n >= 1`, `n <= p.upper`, `poses.size() == n * p.kit_size`, mọi `type_index` hợp lệ, tọa độ/góc hữu hạn, hình tròn có `theta == 0`.
  3. Khôi phục `Placement` bằng `rotate(piece, wrap(theta))` (khớp với `catalog` góc sẵn có nếu lệch $< 10^{-9}\text{ rad}$ để tiết kiệm bộ nhớ, ngược lại giữ `rotated` tùy ý để hỗ trợ mọi góc liên tục!).
  4. **Không tự động xuất lại seed cũ như nghiệm mới nếu không cải thiện:** `Incumbent` ghi nhận `seed_kits = n` làm baseline nội bộ (`best` khởi tạo từ `seed_layout` mà không bắt buộc `strict_check_all` tại biên `1.001 mm` — cho phép nạp cả layout hợp lệ ở sát biên `1.000 mm` từ `Cardinal-Direct` rồi để `Repair` tách lên `k+1`!). Tuy nhiên, `Incumbent::offer(k, layout)` **chỉ chấp nhận** khi `k > seed_kits` và qua đủ `strict_check_all(..., strict_gap = 1.001)`. Nếu hết giờ mà không đạt được `k > seed_kits`, binary xuất `{"n":0,"poses":[]}` (hoặc không ghi đè incumbent bên Python) để coordinator giữ nguyên đúng byte incumbent cũ.

#### Thiết kế bảng trọng số & GLS trong `class Repair`
- Thay `std::map<std::pair<int,int>, int> weights` bằng `std::unordered_map<std::uint64_t, double> weights` với khóa đóng gói `(uint64_t(min(i,j)) << 32) | uint64_t(max(i,j))`.
- Thêm hàm `update_gls_weights(const std::vector<int>& conflicts)`:
  - `legacy`: giữ nguyên hành vi cũ (cộng `+1.0` khi `guide=true`, decay `* 0.875` mỗi 40 sweep).
  - `metr`: tính một lượt mọi cặp đang vi phạm trong `conflicts` để lấy $e_{\max} = \max e_{ij}$; nếu $e_{\max} > 0$, cập nhật $w_{ij} \leftarrow \min(64.0,\; w_{ij} + e_{ij} / e_{\max})$. Decay nhẹ `0.95` mỗi 40 sweep để tránh bão hòa.
  - `sparrow`: tính mọi cặp đang vi phạm trong `conflicts` để lấy $e_{\max}$; với cặp vi phạm cập nhật $w_{ij} \leftarrow \min(64.0,\; w_{ij} \cdot (1.0 + 0.5 \cdot e_{ij} / e_{\max}))$; với mọi cặp còn lại trong `weights` **không** thuộc tập vi phạm hiện tại, cập nhật $w_{ij} \leftarrow \max(1.0,\; 0.90 \cdot w_{ij})$ và xóa nếu $\le 1.0 + 10^{-6}$.

#### Thiết kế Smart Swap (`--swap-mode smart`)
- Khi `move(id, ...)` không tìm được bước dịch/xoay giảm `cost` và `sweep > 0 && layout.size() > 1`:
  - `random`: giữ nguyên `other = rng() % layout.size()`.
  - `smart`:
    1. Với xác suất 50%, thu danh sách các mảnh khác đang thực sự có `pair_penalty > 0` với `id` (blocker trực tiếp); nếu khác rỗng, chọn 1 blocker trong nhóm này.
    2. Ngược lại (hoặc nếu nhóm blocker rỗng), chọn ứng viên từ danh sách **chỉ số mảnh sắp theo diện tích giảm dần** (precomputed một lần khi khởi tạo `Repair`), ưu tiên top 35% mảnh lớn nhất hoặc mảnh có tỷ lệ diện tích $A_{\text{other}} / A_{\text{id}} \in [0.4, 2.5]$.
    3. Thử hoán đổi tâm hộp bao giữa `id` và `other` (kèm kiểm tra tối đa 2 góc xoay căn bản nếu hình dạng có tỷ lệ dài/rộng khác nhau), chấp nhận nếu tổng `cost` mới + phạt tương hỗ giảm thực sự.

---

### 2.2 Giao diện mở rộng của `src/adagraph_nest/r07/sota_native.py`
- Mở rộng hàm `search(...)` và CLI `main(...)` với các tham số tùy chọn (giữ mặc định tương thích ngược):
  - `gls_mode: str = "legacy"` (`choices=("legacy", "metr", "sparrow")`)
  - `swap_mode: str = "random"` (`choices=("random", "smart")`)
  - `seed_raw: bytes | None = None` / `--seed-output PATH` (file JSON đầu ra chuẩn R0.7 đã được kiểm định)
  - `verifier: str = "reference"` (`choices=("reference", "hybrid", "hybrid-fit")`)
  - `native_library: Path | None = None` (`--native-library PATH`, bắt buộc nếu `verifier != "reference"`)
- **Chuyển đổi `seed_raw` (R0.7 bytes) $\to$ `seed-layout.json` (tọa độ local cho `sota_solver.cpp`):**
  - Tái sử dụng logic khớp rigid Procrustes chính xác (`parse_output` + phục hồi `(anchor_x, anchor_y, theta)` của đỉnh `vertices[0]` đối với đa giác, `(cx, cy, 0.0)` đối với đĩa), kiểm tra sai số round-trip $\le 10^{-6}\text{ mm}$ trước khi ghi `seed.json`.
  - Nếu `seed_raw` lỗi hoặc không khớp `problem`, fail-closed (không truyền `--seed-layout`, ghi log cảnh báo và chạy lạnh hoặc báo lỗi rõ theo hợp đồng).
- **Admission qua `hybrid` / `hybrid-fit`:**
  - Khi `verifier in ("hybrid", "hybrid-fit")`, gọi `v063_verify_worker` trong Windows Job Object (cùng cơ chế `DirectSolver._verify` của `v063_hybrid.py`) và rút ngắn `reserve_cap` hợp lý (ví dụ `min(reserve_cap, 4.0)` khi dùng `hybrid-fit` thay vì giữ tới 8–16s) để trả thêm ~4–10 giây tìm kiếm thực tế cho `sota_solver.cpp`.

---

### 2.3 Tích hợp tùy chọn vào `src/adagraph_nest/r07/v063_hybrid.py`
- Thêm operator tùy chọn `team-warm` vào `OPERATORS` và tham số `--team-backend-path`, `--team-gls-mode`, `--team-swap-mode` trong `v063_hybrid.py`:
  - Khi `Cardinal-Direct` gặp stagnation ở `k+1` (đủ `miss_trigger` và `stagnant_seconds`), coordinator có thể gọi `sota_native.search(..., seed_raw=incumbent.raw, gls_mode=..., swap_mode=..., verifier=self.verifier)` trong một lease độc lập.
  - Mọi proposal trả về đều đi qua cổng admission exact-byte của parent; nếu timeout hoặc không đạt `k+1`, incumbent cũ được giữ nguyên 100%.

---

## 3. Chiến lược kiểm thử & đo đối chứng bác bỏ

1. **Unit & Integration Tests (`tests/r07/test_sota_native.py`):**
   - Test CLI validation cho `--gls-mode`, `--swap-mode`, `--verifier`, `--seed-output`.
   - Test chuyển đổi `R0.7 JSON -> seed-layout.json` (đa giác lõm có `vertices[0] != (0,0)`, đa giác xoay góc bất kỳ, hình tròn, kiểm tra sai số round-trip).
   - Test native binary (khi `AGN_TEAM_NATIVE_EXE` được cung cấp):
     - Cả 3 chế độ `legacy`, `metr`, `sparrow` và `smart` swap đều sinh nghiệm qua `verify_bytes` (`VALID`).
     - Test warm-start `--seed-layout`: cấp layout `k=1` (hoặc `k=2`) hợp lệ, chứng minh `sota_solver` tìm được `k+1` qua `verify_bytes`, và khi `--max-k` bằng đúng `seed_kits` thì trả về rỗng `n=0` (không tự báo giả gain).
     - Test tích hợp `hybrid-fit` verifier + fallback an toàn khi `cleanup_confirmed=False`.
2. **Đo đối chứng ghép cặp (Paired Ablation) — Không tự đoán hiệu quả:**
   - Cùng `input`, cùng `seed`, cùng `threads=1`, cùng ngân sách ngoài (ví dụ 30s trên bộ synthetic/development có sẵn):
     - Arm 0: `legacy + random` (đối chứng gốc)
     - Arm 1: `metr + random` (tách riêng tác dụng METR GLS)
     - Arm 2: `sparrow + random` (tách riêng tác dụng Sparrow GLS)
     - Arm 3: `sparrow + smart` (thêm Smart Swap)
     - Arm 4: `sparrow + smart + hybrid-fit` (thêm verifier nhanh)
   - Ghi nhận đầy đủ cả kết quả dương lẫn kết quả âm vào `experiments/V063/KHOA_SOTA_GLS/WORKLOG.md`.

---

## 4. Quy chuẩn lưu nhật ký `.md` trên nhánh `feature/khoa-work`

- `docs/superpowers/specs/2026-12-19-sota-gls-warm-design.md` — Đặc tả thiết kế này.
- `docs/superpowers/plans/2026-12-19-sota-gls-warm-plan.md` — Kế hoạch triển khai chi tiết theo từng task TDD.
- `experiments/V063/KHOA_SOTA_GLS/WORKLOG.md` — Nhật ký sống ghi lại toàn bộ lịch sử: môi trường (`.venv`, phiên bản `g++`, hash binary build), từng commit, lệnh test thực tế, số pass/skip/fail, bảng số liệu đối chứng và quyết định kỹ thuật.
- **Lưu ý `.gitignore`**: Không commit `.venv/`, file `.exe`/`.dll` build cục bộ, hoặc dữ liệu thô vào Git; chỉ lưu mã nguồn, test và báo cáo/log `.md`.
