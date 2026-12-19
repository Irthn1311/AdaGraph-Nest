# NestCore C++ (v0.6.2) — 2D Irregular Nesting Solver

Solver **2D Irregular Nesting** viết mới 100% bằng **C++14 thuần** (zero external dependencies) cho bài toán **IT Hackathon 2026 (HCMIU)**: xếp tối đa số bộ hoàn chỉnh (`n` sets) trên khổ vải `6000 × 1500 mm`, xoay tự do `[0°, 360°)`, không lật gương, khe dao tối thiểu `g = 1.0 mm` giữa 2 mảnh (`0 mm` với biên vải), thời gian tối đa `120 s/test`, tối thiểu hóa diện tích vải thừa `WA = 9,000,000 − n × A_kit (mm²)`.

> **Lưu ý cho đồng đội:** Thư mục `nest_cpp/` hoạt động độc lập hoàn toàn với pipeline Python/Rust trong `src/adagraph_nest/`, không sửa bất kỳ file nào của nhánh `main`. Cả hai hướng có thể chạy song song hoặc ghép thành portfolio khi nộp bài.

---

## 1. Điểm nổi bật của bản v0.6.2

- **Không phụ thuộc thư viện ngoài:** Chỉ cần `g++` (GCC ≥ 6.3 hoặc Clang, chuẩn `-std=c++14`), build trong ~2 giây trên cả Windows và Linux.
- **Đạt 100% hợp lệ trên cả 2 bộ chấm:**
  - `adagraph_nest.r07.verifier` (exact `Fraction`, kiểm định định dạng nộp thi chuẩn R0.7).
  - **Web Checker chính thức của BTC** (`https://it-hackathon-2026.vercel.app/`): đã xử lý sẵn quirk `ft()` (cạnh song song lệch trục bị báo giao nhau) trong `geometry.hpp` và có cờ `--web-out` để xuất JSON thả trực tiếp lên web demo.
- **Tích hợp bộ kiểm định độc lập siêu nhanh (`--verify`):** Kiểm tra cứng toàn bộ biến hình rigid, biên vải, khe dao `1 mm` và đủ quota theo từng bộ chỉ trong `< 30 ms`.
- **Hỗ trợ đa nhân qua `solve_portfolio.py`:** Chạy song song nhiều seed trong cùng 1 giới hạn thời gian và tự động chọn phương án hợp lệ tốt nhất.

---

## 2. Cấu trúc thư mục

```text
nest_cpp/
├── src/
│   ├── types.hpp        # Kiểu dữ liệu lõi: Vec2, AABB, Disk, PieceType, Pose, Problem
│   ├── json_io.hpp      # Parser JSON + xuất output chuẩn thi (--out), web demo (--web-out), SVG (--svg)
│   ├── geometry.hpp     # CDE tách lớp: Spatial Grid → Surrogate Disks → 8-edge Chunk AABB → Exact Dist + web guard
│   ├── verifier.hpp     # Bộ kiểm định độc lập (rigid fit ε=1e-6, biên vải, khe dao 1mm, quota)
│   ├── preprocess.hpp   # Cận trên diện tích U, ưu tiên góc OBB cho mảnh xiên, surrogate disks, motif cặp 180°
│   ├── search.hpp       # Động cơ tìm kiếm: Exact-Quota BLF đa chiến lược + Motif + Dual-Slide + Sparrow GLS
│   └── main.cpp         # CLI entrypoint (--time, --seed, --out, --web-out, --svg, --verify, --quiet)
├── tests/
│   ├── verify_parity.py        # Test 5 ca tổng hợp + 4 ca lỗi (so khớp với exact Fraction verifier)
│   ├── verify_web_checker.mjs  # Tự động chạy đúng JS worker của web checker BTC bằng Node.js
│   ├── benchmark_real.py       # So sánh trực tiếp với baseline AdaGraph-Nest v0.6 / v0.6.1 trên tập dev
│   └── run_experiment.py       # Harness thực nghiệm 24 tập (12 dev + 12 holdout) kiểm định kép
├── solve_portfolio.py   # Launcher đa nhân (chạy song song W worker, chọn kết quả tốt nhất)
├── build.ps1            # Script build nhanh trên Windows (PowerShell + MinGW g++)
├── Makefile             # Build nhanh trên Linux / macOS
└── .gitignore           # Chặn commit binary (.exe), SVG preview và file output tạm
```

---

## 3. Luồng thuật toán (Tóm tắt 1 phút)

```text
Input JSON
   │
   ▼
[1. Preprocess (preprocess.hpp)]
   • Tính cận trên số bộ U = floor(L*W / A_kit)
   • Sinh tập góc xoay ứng viên (ưu tiên {0°,90°,180°,270°}; nếu mảnh xiên có OBB nhỏ hơn >15% → đẩy góc OBB lên đầu)
   • Sinh đĩa nội tiếp đại diện (Surrogate Disks) để loại nhanh va chạm
   • Tìm cặp ghép Motif 180° (2 mảnh lồng khít nhau)
   │
   ▼
[2. Exact-Quota Construction (search.hpp)]
   • Quét thích nghi theo số bộ mục tiêu k (từ cận trên đi xuống / leo lên)
   • BLF 8 chiến lược + ghép Motif + neo mép trên (top-wall flush)
   • Trượt 2 hướng (left-first / down-first) + 3-try min-missing-area burst
   • Kiểm va chạm 4 tầng (geometry.hpp): Spatial Grid → Surrogate Disks → 8-edge Chunk AABB → Exact Segment/Disk
   │
   ▼
[3. Separation & Compaction (Sparrow-style GLS)]
   • Nén trái (Left-Compaction) & nén dải (Strip Compression) để mở khoảng trống sạch
   • Thả bộ k+1 và tối ưu chồng lấn bằng Guided Local Search + Vector-Push Separation
   │
   ▼
[4. Independent Verify & Emit (verifier.hpp + json_io.hpp)]
   • Tự kiểm định trước khi xuất (fail-closed: chỉ giữ bố cục 100% hợp lệ)
   • Xuất JSON chuẩn nộp thi (--out), JSON web demo (--web-out), hoặc ảnh SVG (--svg)
```

---

## 4. Hướng dẫn Build & Chạy nhanh

### Bước 1: Biên dịch

**Windows (PowerShell + MinGW `g++`):**
```powershell
cd nest_cpp
.\build.ps1
```

**Linux / macOS (`g++` hoặc `clang++`):**
```bash
cd nest_cpp
make
```
*(Biên dịch với `-O3 -std=c++14 -Wall -Wextra`, 0 warning.)*

### Bước 2: Chạy giải 1 bài (Đơn nhân)

```powershell
# Xuất file nộp thi chuẩn (--out) và ảnh xem trước (--svg)
.\nest_solver.exe path\to\set_000599.json --time 30 --seed 42 --out out.json --svg preview.svg

# Xuất thêm file thả trực tiếp vào web demo BTC (https://it-hackathon-2026.vercel.app/)
.\nest_solver.exe path\to\set_000599.json --time 30 --out out.json --web-out out_for_web.json
```

### Bước 3: Chạy đa nhân (Khuyên dùng khi chạy giới hạn thi 120s)

```powershell
python solve_portfolio.py path\to\set_000599.json --time 115 --workers 4 --out out.json --svg preview.svg
```

### Bước 4: Tự kiểm định 1 file output bất kỳ

```powershell
.\nest_solver.exe --verify path\to\set_000599.json out.json
```
Kết quả trả về JSON gồm `valid`, `n`, `wa_mm2`, `utilization`, `errors`.

---

## 5. Kết quả thực nghiệm đã kiểm chứng

### A. Kiểm định tổng quát 24 tập dữ liệu thật (`v0.6.1`, 1 nhân, 30s/tập)

Toàn bộ 24/24 output đều **PASS cả 2 bộ kiểm định** (`adagraph_nest.r07.verifier` + JS worker của web checker BTC, `0` lỗi khe dao / `0` lỗi biên):

| Nhóm dữ liệu | Số tập | NestCore C++ v0.6.1 (30s, 1-core) | AdaGraph v0.6.1 PackingSolver (30s) | Chênh lệch |
|---|---:|---:|---:|---:|
| **12 tập Dev chính thức** | 12 | **235 bộ** / **28.65 m²** WA (TB util 73.5%) | 221 bộ / 31.99 m² WA | **+14 bộ (−10.42% WA)**, W/T/L = 5/4/3 |
| **12 tập Holdout chưa từng nhìn** | 12 | **184 bộ** / **29.34 m²** WA (TB util 72.8%) | — | Không có dấu hiệu overfit (−0.7% util) |

### B. Kết quả nâng cấp `v0.6.2` (1 nhân, 30s/tập, 4 ca Dev đại diện + Edge Cases)

`v0.6.2` bổ sung ưu tiên góc OBB cho mảnh xiên, neo mép trên (top-wall flush), trượt 2 hướng (`left-first` / `down-first`) và 3-try min-missing-area burst:

| Tập test | AdaGraph v0.6.1 (30s) | NestCore v0.6.1 (30s) | **NestCore v0.6.2 (30s)** | Ghi chú |
|---|---:|---:|---:|---|
| `set_000855.json` (30 mảnh/bộ) | 8 bộ | 9 bộ | **9 bộ** | +1 bộ so với baseline |
| `set_000599.json` (27 mảnh/bộ) | 12 bộ | 13 bộ | **14 bộ** | +2 bộ so với baseline |
| `set_000755.json` (20 mảnh/bộ) | 25 bộ | 28 bộ | **28 bộ** | +3 bộ so với baseline |
| `set_000382.json` (18 mảnh/bộ) | 32 bộ | 32 bộ | **33 bộ** | +1 bộ so với baseline |
| **Tổng 4 ca đại diện** | **77 bộ** (10.64 m²) | **82 bộ** (9.69 m²) | **84 bộ (9.30 m²)** | **+7 bộ (−12.6% WA)** |
| `03_slanted_non_cardinal` (mảnh xiên 37°) | — | 4 bộ | **9 bộ (89.2% util)** | Tăng hơn gấp đôi nhờ ưu tiên OBB |

### C. Giới hạn hiện tại & Hướng phát triển tiếp

- **Chưa đo đủ 120s cho `v0.6.2`:** Các bảng trên đo ở ngân sách **30s / 1 nhân**. Ở mốc thi thật 120s, cần đo thêm bản `v0.6.2` cả chế độ 1 nhân và 4 nhân (`solve_portfolio.py`) trên toàn bộ 12 tập dev + holdout để so trực tiếp với mốc 120s của `AdaGraph-Nest`.
- **Dư địa cải thiện mạnh nhất ở 90 giây cuối:** Hiện BLF đạt trần trong ~15–20s đầu; để vượt ngưỡng 80%+ mật độ trên các bộ nhiều mảnh, hướng tiếp theo là nâng cấp pha tách chồng lấn GLS dùng đa giác xấp xỉ nhẹ (proxy) có kiểm định lại bằng hình học gốc, kết hợp tìm kiếm song song đa seed.

---

## 6. Chạy bộ Test & Tái lập kết quả

```powershell
# 1. Chạy bộ parity test (5 ca tổng hợp + 4 ca lỗi, đối chiếu exact Fraction verifier)
python tests/verify_parity.py

# 2. Kiểm tra 1 output bất kỳ bằng đúng engine Web Checker của BTC (cần Node.js >= 18)
node tests/verify_web_checker.mjs path\to\input.json path\to\output_for_web.json

# 3. Chạy benchmark trên tập dữ liệu ITHackathon (mặc định đọc ../ITHackathon_data/train hoặc biến môi trường ITHACKATHON_DATA_DIR)
python tests/benchmark_real.py --time 30 --limit 4
```
