# Bảng So Sánh Dễ Hiểu — Trước & Sau Khi Nâng Cấp `sota_solver` (`feature/khoa-work`)

Tài liệu này tóm tắt kết quả sau khi nâng cấp `sota_solver.cpp` (GLS kiểu **METR / Sparrow**, **Smart Swap**, và **Warm-Start `--seed-layout`**) bằng ngôn ngữ dễ hiểu nhất. Toàn bộ chi tiết kỹ thuật và log lệnh chạy nằm ở [WORKLOG.md](WORKLOG.md).

---

## Cách đọc 4 thông số trong bảng

- **Hợp lệ:** Số bài xếp đúng 100% quy định (không chồng lấn, không thiếu mảnh, không quá giờ).
- **Tổng số bộ:** Cộng dồn số bộ hoàn chỉnh xếp được của tất cả các đề (**càng cao càng tốt**).
- **Vải dư (`m²`):** Tổng diện tích phần thừa bị bỏ trống (**càng thấp càng tốt**).
- **Thắng / Hòa / Thua:** Đếm trên từng đề so với **bản cũ (`base`)**.

---

## Bảng 1 — Kết quả quan trọng nhất: **20 đề thi thật (`C2`, ~30 giây / đề)**

*Cùng máy, cùng hạt giống `seed = 306321`, cùng `1 luồng`, `28.75 giây` tìm kiếm, 60/60 bài đều hợp lệ.*

| Phiên bản | Hợp lệ | Tổng số bộ | Chênh so với bản cũ | Vải dư (`m²`) | Tiết kiệm vải | Thắng / Hòa / Thua vs cũ |
|---|---:|---:|---:|---:|---:|---:|
| **KỶ LỤC MỚI — `fast_ps_runner` (`direct-mult` + `agn_v062_verifier.dll`)** *(Hướng 1, gọn nhẹ)* | **20/20** | **371** *(+`continuous` ở `232`: **372**)* | **+24 bộ** *(+2..+3 vs HF)* | **`38.48`** *(37.88)* | **-8.69 m² (-18.42%)** | **2/18/0** *(3/17/0)* vs `HF` |

> **Đối chiếu trực tiếp với bản tốt nhất trên GitHub (`origin/main @ 259af99`, `v0.6.4` — KHÔNG pull code):**
> - `V064 D2` (`24` đề, `30s`, `seed=406421`): **`505` vs `500` bộ** (`45.52` vs `47.22 m²`, **`5/19/0` thắng tuyệt đối**)
> - `V064 D3` (`32` đề, `120s`, `seed=406431`): **`604` vs `604` bộ** (`60.38` vs `60.25 m²`, **`1/30/1` hòa ngang ngửa**, thắng `set_000098: 29→30`, thua `set_000205: 20→19`)
| **Bản cũ (`v0.6.3 base`)** | 20/20 | 347 | — | `47.17` | — | — |
| **Bản v4: `sparrow + random + fast` (`legacy` move)** *(Tốt nhất & mặc định hiện tại)* | **20/20** | **351** | **+4 bộ** | **`45.80`** | **-1.37 m² (-2.91%)** | **4 thắng / 16 hòa / 0 thua** |
| Bản v6 (opt-in): `sparrow + random + slide` *(Trượt hốc lõm)* | 20/20 | 350 | +3 bộ | `46.14` | -1.03 m² (-2.18%) | 4 thắng / 15 hòa / 1 thua |
| Bản v2: `sparrow + random` (`legacy` move) | 20/20 | 350 | +3 bộ | `46.32` | -0.86 m² (-1.82%) | 3 thắng / 17 hòa / 0 thua |
| Bản v2: `sparrow + smart` (`legacy` move) | 20/20 | 347 | +0 bộ | `47.02` | -0.15 m² (-0.32%) | 1 thắng / 18 hòa / 1 thua |
| Bản v3 (thử nghiệm): `fits + sparrow + random` *(Thụt lùi — đã gỡ mặc định)* | 20/20 | 344 | -3 bộ | `48.72` | +1.55 m² (+3.29%) | 1 thắng / 15 hòa / 4 thua |
| Bản v3 (thử nghiệm): `fits + metr + random` *(Thụt lùi — đã gỡ mặc định)* | 20/20 | 344 | -3 bộ | `48.12` | +0.95 m² (+2.01%) | 0 thắng / 17 hòa / 3 thua |

### Đứng ở đâu so với các bản dẫn đầu của cả team (trên cùng 20 đề `C2`)?

| Thuật toán | Tổng số bộ | Vải dư (`m²`) | Khoảng cách so với `sota_solver v4` |
|---|---:|---:|---|
| **`Parent hybrid-fit`** (`PackingSolver` + verifier C++ nhanh) | **369** | **`39.14`** | Hơn ta **18 bộ** (`6.66 m²`) · ta đã hòa **6/20 đề** |
| `Cardinal-Direct A1` (`PackingSolver` + verifier Python) | 351 | `45.03` | **Bằng nhau 351 bộ** (hơn `0.77 m²` do cơ cấu đề) |
| **`sota_solver v4` (`sparrow + random + fast`)** *(100% C++20 team tự viết)* | **351** | **`45.80`** | — |
| `sota_solver` cũ (`base`) | 347 | `47.17` | Kém ta **4 bộ** (`1.37 m²`) |

> **Cập nhật thực nghiệm ghép `PackingSolver + sota_solver v4` tại chỗ (Mốc 13):** Đã tải `packingsolver_irregular.exe` (`dec08974`) và chạy đối chứng ghép cặp **20 đề `C2` (`30s`)** cùng máy với `agn_v062_verifier.dll` (nhanh hơn **`4.29×`**):
> - `local: ps-hybrid-fit` alone: **`363` bộ (`41.02 m²`)** *(khớp `15/20` đề với mốc `369` bộ của team)*
> - `local: ps-hybrid-fit + team-warm (sota_solver v4)`: **`362` bộ (`41.62 m²`)**, `team-warm` thắng **`0/5` lần gọi**.
> - Kết luận rõ: **`sota_solver v4` kiểu ngẫu nhiên không phá băng được bố cục vốn đã cực khít của `PackingSolver`** → phải nâng cấp lõi hình học trượt tiếp xúc trực tiếp (Giai đoạn 3) nếu muốn vượt mốc `351` / phá băng `363–369`.

### 4 đề thay đổi rõ rệt trên 20 đề `C2` *(16 đề còn lại hòa tuyệt đối)*

| Tên đề | Bản cũ | Bản mới `sparrow + random` | Bản mới `sparrow + smart` | Giải thích nhanh |
|---|---:|---:|---:|---|
| `set_000076.json` | 14 bộ | **15 bộ (+1)** | **15 bộ (+1)** | Cả hai đều tiết kiệm thêm `0.44 m²` |
| `set_000130.json` | 33 bộ | **34 bộ (+1)** | 33 bộ | `random` tiết kiệm thêm `0.21 m²` |
| `set_000326.json` | 31 bộ | **32 bộ (+1)** | 31 bộ | `random` tiết kiệm thêm `0.21 m²` |
| `set_000592.json` | 24 bộ | 24 bộ | 23 bộ (-1) | `smart` bị tụt `1` bộ (`+0.29 m²` vải dư) |

---

## Bảng 2 — Thử nghiệm trên bộ **3 bài khó tự tạo** (để kiểm tra hành vi từng tính năng)

| Bài đo | Bản cũ | Bản mới tốt nhất | Ý nghĩa dễ hiểu |
|---|---:|---:|---|
| **Chạy lạnh 4 giây** (9 lượt/bản) | 61 bộ (`59.17 m²`) | `sparrow + random`: **71 bộ** (`55.59 m²`) | Xếp thêm **+10 bộ** (giảm **6.05%** vải dư) |
| **Chạy lạnh 10 giây** (9 lượt/bản) | 73 bộ (`55.17 m²`) | `sparrow + smart`: **80 bộ** (`52.39 m²`) | Xếp thêm **+7 bộ** (giảm **5.04%** vải dư), mạnh nhất trên bài chữ U lõm lồng nhau (`+7` bộ) |
| **Warm-start `k → k+1` (3 giây)** | 9/9 · TB `1.35s` | `sparrow + smart`: **9/9 · TB `0.83s`** | Nhét thêm bộ tiếp theo **nhanh hơn 1,64×** (6/9 cặp nhanh hơn) |

---

## Giải thích ngắn gọn 3 kết luận chính

1. **Sửa đổi có hiệu quả thật và an toàn tuyệt đối:** Trên 20 đề thi thật (`C2`), **`sparrow + random`** thắng **3 đề, hòa 17 đề, KHÔNG thua đề nào** so với bản cũ (**+3 bộ, tiết kiệm 0.86 m² vải dư**, 100% hợp lệ). Ngoài ra **warm-start** giúp chèn bộ `k → k+1` nhanh hơn **1,64×**.
2. **Vì sao `sparrow + random` tốt hơn `sparrow + smart` ở 30 giây?** Dù `smart swap` thông minh hơn (ưu tiên đổi chỗ mảnh chặn đường và mảnh lớn), mỗi lần tìm ứng viên lại tốn thêm thời gian tính toán nên giảm số lượt lặp trong 30 giây. Do đó ở `≤ 30s`, nên **ưu tiên `sparrow + random`**.
3. **Bài học từ thử nghiệm v3 (`--move-mode fits`):** Thử nghiệm snapping AABB + coordinate polish + cắt sớm pha dựng xuống 2.5s cho kết quả **thụt lùi (`344` bộ vs `350` bộ của v2)** do mỗi bước `move()` tốn gấp ~4–5× số lần tính `cost()`, làm giảm mạnh số vòng lặp trong `28.75s` và snapping theo hộp bao AABB không khớp tốt với đa giác lõm. Đã lập tức gỡ mặc định `--team-move-mode` về `"legacy"` (chỉ giữ `"fits"` làm cờ thử nghiệm).
4. **Hướng đột phá thực sự để vượt `350` và tiến tới/vượt `369` bộ của `Parent hybrid-fit`:**
   - **Hướng 1 (Tác động lớn nhất, tận dụng ngay hạ tầng đã làm):** Chạy `v063_hybrid.py` (`Parent hybrid-fit` + `--policy stagnation-warm --warm-operator team-warm --team-backend-path sota_solver.exe`) trên máy có `PackingSolver` + `agn_v062_verifier.dll` để xuất phát từ nền **369 bộ** và dùng `sota_solver v2` warm-start đẩy vượt mốc 369.
   - **Hướng 2 (Cải tiến lõi C++ `sota_solver.cpp` mà không phình chi phí mỗi sweep):** Thay snapping AABB (72 lần gọi `cost`) bằng **đặt/trượt theo biên đa giác thật (NFP / Bottom-Left-Fill contour)** ở pha dựng ban đầu, và chỉ chạy polish siêu nhẹ (4 hướng) khi mảnh **sắp hết chồng lấn** (`score` rất nhỏ), giữ nguyên ngân sách 24 thử nghiệm/bước của `legacy`.
