# Kế hoạch Triển khai Kỹ thuật (Handoff cho Codex CLI) — Branch `feat/linux-sota-a2`

## 1. Bối cảnh & Mục tiêu
Repository `AdaGraph-Nest` hiện ở checkpoint `v0.6.1 (A0–A1)`, chạy tham chiếu trên Windows (`runner.py` yêu cầu Windows Job Objects) và dựa vào binary `packingsolver_irregular.exe` bên ngoài cho nhánh hiệu năng cao. Trên môi trường Linux hiện tại:
1. `src/adagraph_nest/r07/runner.py` chặn `os.name != "nt"`, khiến `solve.py` và `isolated_verify.py` không chạy được trên Linux.
2. Các engine Python thuần (`D0`, `D1`, `D6`) bị nghẽn tốc độ hình học khi xử lý rập quần 4–96 đỉnh trên tấm $6000 \times 1500\text{ mm}$.
3. Dữ liệu huấn luyện thực tế đã có sẵn tại `../dataset/train/set_000000.json` ... `set_000999.json` (1.000 file JSON đúng định dạng đề thi IT Hackathon 2026).

**Mục tiêu của kế hoạch này** (tuân thủ nghiêm ngặt `AGENTS.md` và hợp đồng `R0.7`):
- **Mục tiêu 1 (Cross-platform Linux Runtime)**: Bổ sung nhánh thực thi POSIX/Linux an toàn vào `runner.py` và khóa file POSIX vào `v06_parallel.py` (giữ nguyên 100% nhánh Windows `os.name == "nt"` và không phá vỡ bất kỳ test cũ nào).
- **Mục tiêu 2 (C++20 SOTA Native Hybrid Engine — `sota_native`)**: Xây dựng bộ giải C++20 hiệu năng cao tự chứa (`g++ -O3 -std=c++20 -pthread`), kết hợp các cơ chế SOTA 2025–2026:
  1. *Smart Garment Orientations* (góc cardinal $0^\circ, 90^\circ, 180^\circ, 270^\circ$ + góc căn trục cạnh dài nhất & Minimum Bounding Box).
  2. *Multi-Kit Interleaved Skyline / Bottom-Left Contact Packing + Periodic Block Tiling* (sinh nhanh nghiệm sạch mật độ cao trong $< 1\text{s}$).
  3. *Feasibility Overlap-Minimization với Guided Local Search (GLS) + Iterative Wall Compression* (theo tư tưởng `Sparrow`/`jagua-rs`: dùng hình tròn đại diện nội thất *Inner Surrogate Poles* + lưới không gian + exact segment-segment/point-in-polygon distance để giải tỏa chồng lấn ở mục tiêu $k = b + 1$ bộ với góc xoay liên tục và dịch chuyển mịn).
- **Mục tiêu 3 (Fail-Closed Verification & Dataset Benchmark)**: Mọi nghiệm sinh ra đều chuyển về `Pose` chuẩn của `problem.py`, tuần tự hóa qua `problem.serialize(problem, poses)` và **bắt buộc vượt qua bộ kiểm định độc lập số hữu tỷ chính xác `verifier.verify_bytes(problem, raw)`** trước khi commit làm incumbent. Kèm script benchmark & xuất SVG trực quan trên `../dataset/train/`.

---

## 2. Quy tắc Bất biến (Bắt buộc tuân thủ từ `AGENTS.md`)
1. **Không sửa nhánh `main`**: Toàn bộ công việc thực hiện trên branch `feat/linux-sota-a2`.
2. **Hợp đồng hình học R0.7**:
   - Tấm $L = 6000\text{ mm}, W = 1500\text{ mm}$, gốc $(0,0)$ dưới-trái, $y$ hướng lên.
   - Đủ `quantity` cho mọi loại mảnh trong mỗi bộ (`set_id = 1..n`).
   - Chỉ xoay $\theta \in [0, 2\pi)$ và tịnh tiến, **tuyệt đối không lật (no reflection)**.
   - Trong `problem.Pose(uid, type_index, anchor_x_mm, anchor_y_mm, theta_rad, provenance)`:
     - Với đa giác: neo `(anchor_x_mm, anchor_y_mm)` là vị trí sau biến đổi của **đỉnh đầu tiên `piece.vertices[0]`**; đỉnh thứ $j$ được tính bởi `anchor + Rot(theta_rad) * (v_j - v_0)`.
     - Với hình tròn (`radius` nguyên $\ge 1$): neo là tâm `(center_x, center_y)` và `theta_rad == 0.0`.
   - Mảnh chạm mép vải được phép ($[0, L] \times [0, W]$); khoảng cách Euclid nhỏ nhất giữa **mọi cặp mảnh** $\ge 1\text{ mm}$ (trong C++ search nên dùng biên an toàn `GAP_SEARCH = 1.002` mm và `WALL_MARGIN = 0.001` mm để tránh sai số float khi serialize sang JSON).
3. **Fail-Closed Verification**: Chỉ xuất và ghi nhận điểm $n$ sau khi `adagraph_nest.r07.verifier.verify_bytes(problem, raw)` trả về `verdict == "VALID"`. Tách biệt tuyệt đối `stdout` (chỉ chứa JSON kết quả đề thi) khỏi `stderr` (log/diagnostics). Không truy cập mạng khi giải.

---

## 3. Các Hạng mục Công việc Chi tiết (Workstreams)

### Workstream 1: Hỗ trợ POSIX / Linux cho `runner.py` & `v06_parallel.py`
1. **File `src/adagraph_nest/r07/runner.py`**:
   - Giữ nguyên toàn bộ code Windows (`os.name == "nt"`).
   - Bổ sung hàm `_run_invocation_posix(...)` và điều hướng trong `run_invocation(...)` khi `os.name == "posix"`:
     - Kiểm tra tham số đầu vào tương đương (`wall_seconds > 0`, `0 < cleanup_reserve_seconds < wall_seconds`, `stdout_path` và `stderr_path` là 2 file thường tách biệt, không chứa ký tự NUL; trên POSIX cho phép thực thi binary/script chuẩn không bị chặn bởi kiểm tra `.bat`/`.cmd`).
     - Mở `os.devnull` cho stdin, truncate `stdout_path` và `stderr_path`.
     - Khởi chạy tiến trình con bằng `subprocess.Popen` với `start_new_session=True` (tạo process group riêng `pgid = proc.pid`). Nếu có `job_affinity_mask` trên Linux, hỗ trợ ánh xạ bitmask sang `os.sched_setaffinity` trong `preexec_fn` (bỏ qua an toàn nếu OS/container hạn chế); nếu có `job_memory_limit_bytes`, đặt `RLIMIT_AS` một cách bảo thủ nếu khả thi hoặc theo dõi RSS qua `/proc`.
     - Theo dõi tiến trình đến `cutoff = deadline - cleanup_reserve_seconds` (nếu `sample_working_set=True`, đọc RSS của cây tiến trình thuộc `pgid` từ `/proc/<pid>/statm` mỗi ~50–100ms).
     - Khi tiến trình gốc thoát hoặc chạm `cutoff` (`status = "timed_out"`): kiểm tra xem trong process group `pgid` còn tiến trình sống không (`os.killpg(pgid, 0)`). Nếu còn, gửi `SIGTERM` rồi `SIGKILL` tới toàn bộ `pgid`, chờ đến khi `proc.wait()` hoàn tất và `os.killpg(pgid, 0)` báo `ProcessLookupError` trước `deadline` mới đặt `cleanup_confirmed = True`.
     - Thu nhận `cpu_seconds` và `reported_peak_job_memory_bytes` (qua `resource.getrusage` / `os.wait4` hoặc `/proc` sampler).
2. **File `src/adagraph_nest/r07/v06_parallel.py` & `src/adagraph_nest/r07/benchmark.py`**:
   - Ở `v06_parallel.py` nơi dùng `import msvcrt`, bổ sung nhánh POSIX dùng `fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)` và `fcntl.LOCK_UN` để chạy song song đa tiến trình trên Linux không lỗi import.
   - Ở `benchmark.py` nơi kiểm tra cứng `argv[0]` phải kết thúc bằng `.exe`: giữ nguyên quy tắc `.exe` khi `os.name == "nt"`, còn khi `os.name == "posix"` thì kiểm tra `argv[0]` là file thực thi hợp lệ (`os.path.isfile` & `os.access(..., os.X_OK)`, từ chối `.bat`/`.cmd`) để toàn bộ 7 test manifest trong `tests/r07/test_benchmark.py` PASS trên Linux (hiện tại chạy `.venv/bin/python -m pytest tests/r07 -q` từ thư mục gốc `AdaGraph-Nest` đang có 506 passed, 7 failed chỉ vì check `.exe` này).
3. **Test `tests/r07/test_linux_runner.py`**:
   - Kiểm tra chạy lệnh thành công, capture đúng `stdout`/`stderr`.
   - Kiểm tra timeout khi tiến trình cha đẻ tiến trình con (`sleep`), xác nhận toàn bộ process group bị diệt sạch (`status == "timed_out"`, `cleanup_confirmed == True`, `deadline_met == True`).
   - Kiểm tra `IsolatedVerifier` và `adagraph_nest.r07.solve` chạy end-to-end thành công với engine `D0` trên Linux.

---

### Workstream 2: Bộ giải Native C++20 SOTA (`sota_solver.cpp` + `sota_native.py`)
1. **File C++20 `src/adagraph_nest/r07/cpp/sota_solver.cpp`**:
   - Không phụ thuộc thư viện C++ bên ngoài (chỉ dùng STL C++20 + `<thread>`, `<atomic>`, `<cmath>`, `<chrono>`), biên dịch sạch với `g++ -O3 -std=c++20 -pthread`.
   - Giao diện CLI của binary C++:
     `sota_solver <input.json> --seconds <float> --seed <int> [--threads <int>] [--max-k <int>]`
     - `stdout`: JSON danh sách poses tốt nhất tìm được `{"n": best_k, "poses": [{"type_index": i, "x": ax, "y": ay, "theta": rad}, ...]}` (in số thực `%.12f` với `0 <= theta < 2*pi`, hình tròn `theta = 0`).
     - `stderr`: log tiến độ theo dòng JSONL (số bộ tìm được theo thời gian, không lẫn vào `stdout`).
   - **Kiến trúc thuật toán bên trong `sota_solver.cpp`**:
     - **A. Tiền xử lý Hình học & Góc thông minh**:
       - Đọc đa giác gốc (hoặc đĩa tròn `radius`), quy tâm/neo về `v_0` (`dx = v_j.x - v_0.x`, `dy = v_j.y - v_0.y`) khớp tuyệt đối công thức của `problem.py`.
       - Tính diện tích bộ $A_{\text{kit}}$ và cận trên diện tích $U = \lfloor (L \cdot W) / A_{\text{kit}} \rfloor$.
       - Sinh 12–16 góc ứng viên tốt nhất cho mỗi đa giác: $\{0, 90, 180, 270^\circ\}$ + các góc xoay đưa 2 cạnh dài nhất và trục chính của Minimum-Height Bounding Box về song song trục $X$ và trục $Y$.
       - Tính sẵn cho mỗi đa giác một tập **Inner Circle Surrogates (3–6 hình tròn nội tiếp *Poles*)** bằng cách lấy các điểm mẫu bên trong đa giác và bán kính bằng khoảng cách tới biên gần nhất $\rightarrow$ giúp tính độ lún sâu (*penetration depth*) trong $O(1)$ khi hai đa giác đè lên nhau!
       - Dùng biên an toàn `GAP = 1.002` mm giữa mọi cặp mảnh và `WALL_PAD = 0.001` mm với 4 biên tấm $[0, L] \times [0, W]$.
     - **B. Hệ thống Kiểm tra Khoảng cách Chính xác & Nhanh**:
       - *Broad-phase*: Hộp bao AABB + Uniform Spatial Grid (kích thước ô $\sim 128\text{ mm}$).
       - *Narrow-phase*:
         - `disk-disk`, `disk-poly`, `poly-poly`: Kiểm tra giao đoạn–đoạn, điểm-trong-đa-giác (ray-casting cho cả hai chiều để bắt containment), và bình phương khoảng cách ngắn nhất đoạn–đoạn.
         - Hàm `strict_check_all(...)`: Xác nhận toàn bộ $k$ bộ nằm trong $[0.001, L-0.001] \times [0.001, W-0.001]$ và mọi cặp mảnh cách nhau $\ge 1.001\text{ mm}$ trước khi công bố đạt $k$ bộ.
     - **C. Pha 1 — Multi-Start Interleaved Kit Skyline / Contact Builder + Periodic Strip Tiling (Khởi tạo cực nhanh `< 15%` thời gian)**:
       - Chiến lược 1 (*Periodic Block Tiling*): Nén thật chặt 1 bộ (và cụm 2 bộ đan nhau) sát biên trái để tìm bề rộng span $\Delta X$ nhỏ nhất dọc chiều cao $W = 1500$, sau đó lát lặp tuần hoàn dọc $L = 6000$ và nhét thêm các bộ bổ sung vào phần đất trống bên phải!
       - Chiến lược 2 (*Full-Sheet Multi-Kit Skyline / Bottom-Left Contact*): Đặt xen kẽ nhiều bộ trực tiếp trên toàn tấm $6000 \times 1500$ với nhiều thứ tự ưu tiên khác nhau (diện tích giảm dần, chiều dài giảm dần, độ lõm cao trước + mảnh nhỏ lấp khe sau) trên nhiều luồng. Với mỗi mảnh, tìm vị trí đặt có $x$ nhỏ nhất (hoặc độ khít tiếp xúc tốt nhất) bằng tìm kiếm nhị phân theo $X$ trên các mức ứng viên $Y$ (gồm $Y = \text{biên dưới}$ và $Y$ tiếp xúc đỉnh/cạnh mảnh lân cận) trên toàn bộ tập góc thông minh!
     - **D. Pha 2 — SOTA Feasibility Overlap-Minimization (`Sparrow`-style Guided Local Search + Wall Compression, `85%` thời gian còn lại)**:
       - Từ số bộ sạch hiện tại $b$, đặt mục tiêu $k = b + 1$ (nếu $k \le U$).
       - Khởi tạo $k$ bộ: giữ bố trí $b$ bộ tốt nhất (hoặc nén từ dải $(b+1)$ bộ có chiều dài $L_{\text{strip}} > 6000$ về $6000$) và đặt các mảnh của bộ thứ $b+1$ vào các hốc có tổng phạt thấp nhất.
       - Chạy đa luồng song song (mỗi luồng 1 seed):
         - Hàm phạt $E = \sum_i W_{\text{wall}} \cdot \text{wall\_pen}(i) + \sum_{i < j} w_{ij} \cdot \text{pair\_pen}(i, j)$, trong đó `pair_pen` kết hợp độ lún của *Inner Poles*, độ giao AABB/cạnh, và bình phương thiếu hụt khe $\max(0, \text{GAP} - d)^2$.
         - Mỗi vòng lặp chọn một mảnh đang có va chạm ($E_i > 0$): thử dịch chuyển bước lớn/vừa/mịn $(\Delta x, \Delta y)$, xoay góc liên tục nhỏ $\Delta\theta \in [-0.25, +0.25]\text{ rad}$, xoay sang tập góc thông minh, hoán đổi vị trí với mảnh gần đó (swap), hoặc *teleport* sang vị trí mẫu ít va chạm nhất trên tấm.
         - Chấp nhận bước đi giảm phạt (hoặc Simulated Annealing nhẹ), cập nhật lưới không gian tăng dần (incremental update chỉ cho mảnh vừa dịch chuyển — $O(\text{neighbors})$ mỗi bước!).
         - Khi kẹt ở cực trị cục bộ, tăng trọng số phạt $w_{ij} \leftarrow w_{ij} + 1$ cho các cặp đang va chạm (**Guided Local Search**) để buộc chúng tách nhau ra; định kỳ co nhẹ các mảnh về phía trái để mở khoảng trống bên phải.
         - Ngay khi tổng va chạm $= 0$ và `strict_check_all` đạt $\rightarrow$ cập nhật `best_k = k` (thread-safe), lưu nghiệm, và tự động nâng mục tiêu lên $k + 1$!

2. **File Python Wrapper & CLI `src/adagraph_nest/r07/sota_native.py`**:
   - Tự động biên dịch `sota_solver.cpp` bằng `g++ -O3 -std=c++20 -pthread` vào thư mục cache cục bộ (ví dụ `.cache/adagraph_sota/` hoặc `/tmp/adagraph_sota_<hash>`) khi binary chưa tồn tại hoặc file `.cpp` mới hơn (kiểm tra mtime/sha256, khóa file an toàn khi nhiều process cùng gọi).
   - Cung cấp hàm `run_sota(problem, *, deadline, seed=0, threads=None)` và CLI chuẩn:
     `python -m adagraph_nest.r07.sota_native <input.json> --seconds <float> --seed <int> [--threads <int>]`
   - **Quản lý Quỹ dự phòng Kiểm định (`Verification Reserve`)**:
     - Giữ lại quỹ thời gian an toàn cuối hạn chót (ví dụ `reserve = min(6.0, max(1.5, 0.12 * total_seconds))`) cho khâu serialize + `verifier.verify_bytes(problem, raw)`.
     - Chạy `sota_solver` qua `run_invocation` (hoặc subprocess process-group có timeout cứng `deadline - reserve`).
     - Chuyển danh sách poses từ C++ sang `tuple[Pose, ...]`, gọi `raw = serialize(problem, poses)`, sau đó gọi **`token = verify_bytes(problem, raw)`**.
     - Nếu `token.verdict == "VALID"` và `token.n > 0`: xuất đúng `raw` ra `stdout.buffer`! Nếu thất bại hoặc rỗng: fallback an toàn về `empty_output()` (luôn hợp lệ theo R0.7).
   - Tích hợp thêm lựa chọn `"D7"` (ánh xạ tới `sota_native`) vào `ENGINES` của `engine_worker.py` nếu không làm ảnh hưởng các test hiện hữu (kiểm tra kỹ `tests/r07/` xem có test nào assert cứng `ENGINES == ("D0", ..., "D6")` không — nếu có test assert cứng tuple `ENGINES`, giữ nguyên `ENGINES` cũ và cung cấp entry point `adagraph_nest.r07.sota_native` độc lập + flag `--engine sota` riêng hoặc module riêng để 100% test cũ đều PASS!).

---

### Workstream 3: Script Benchmark Dataset & Xuất SVG (`scripts/r07/run_dataset_bench.py`)
Tạo script `scripts/r07/run_dataset_bench.py` hỗ trợ:
- Tham số: `--dataset-dir ../dataset/train`, `--cases <danh sách hoặc số lượng mẫu phân tầng>`, `--seconds <float>`, `--threads <int>`, `--compare-d0`, `--out-dir results/linux_sota_bench`.
- Với mỗi file input:
  1. Tính diện tích 1 bộ $A_{\text{kit}}$ và cận trên diện tích $U_{\text{area}} = \lfloor (L \cdot W) / A_{\text{kit}} \rfloor$.
  2. Chạy `sota_native` (và tùy chọn chạy đối chứng `D0` cùng thời gian) với đo `monotonic()` đầu-cuối.
  3. Kiểm định độc lập từng chuỗi byte JSON đầu ra bằng `verifier.verify_bytes(problem, raw)` và `isolated_verify`.
  4. Xuất file `.svg` trực quan hóa cách xếp mảnh theo màu từng `set_id` (lưu ý đảo trục $y$: `svg_y = W - y` để hiển thị đúng chiều không bị lật gương!).
  5. Ghi bảng tổng kết ra `summary.json` và `REPORT.md` gồm: `case`, `num_types`, `pieces_per_kit`, `U_area`, `n_d0`, `n_sota`, `utilization_%`, `WA_m2`, `wall_s`, `verdict`.

---

## 4. Tiêu chuẩn Nghiệm thu (Definition of Done)
1. `pytest tests/r07 -q` chạy bằng `.venv/bin/python` đạt **0 failed** (các test Windows-specific giữ skip như thiết kế, toàn bộ test core/geometry/verifier/linux_runner/sota_native đều PASS).
2. `sota_native` biên dịch C++20 sạch không lỗi, chạy thử nghiệm trên ít nhất **12 file thực tế** từ `../dataset/train/` (trải đều các mức số mảnh/bộ nhỏ, vừa, lớn):
   - **100% kết quả đạt `VALID`** qua `adagraph_nest.r07.verifier.verify_bytes`.
   - Hoàn thành đúng trong ngân sách thời gian quy định (`wall_s <= budget`).
   - Vượt trội rõ rệt về số bộ $n$ và giảm mạnh Tổng $\text{WA}$ so với baseline `D0` trên cùng ngân sách thời gian.
   - Sinh được file `.svg` và bảng báo cáo `results/linux_sota_bench/REPORT.md`.
3. `git status` sạch các file rác/tạm (nhờ `.gitignore`), chỉ chứa source code, test và tài liệu hợp lệ trên nhánh `feat/linux-sota-a2`.
