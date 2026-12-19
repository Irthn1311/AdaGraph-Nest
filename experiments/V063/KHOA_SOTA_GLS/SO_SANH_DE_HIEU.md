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
| **Bản cũ (`v0.6.3 base`)** | 20/20 | 347 | — | `47.17` | — | — |
| **Bản mới: `sparrow + random`** *(Tốt nhất hiện tại)* | **20/20** | **350** | **+3 bộ** | **`46.32`** | **-0.86 m² (-1.82%)** | **3 thắng / 17 hòa / 0 thua** |
| Bản mới: `sparrow + smart` | 20/20 | 347 | +0 bộ | `47.02` | -0.15 m² (-0.32%) | 1 thắng / 18 hòa / 1 thua |

### Đứng ở đâu so với các bản dẫn đầu của cả team (trên cùng 20 đề `C2`)?

| Thuật toán | Tổng số bộ | Vải dư (`m²`) | Khoảng cách so với `sparrow + random` |
|---|---:|---:|---|
| **`Parent hybrid-fit`** (`PackingSolver` + verifier C++ nhanh) | **369** | **`39.14`** | Đang hơn ta **19 bộ** (`7.18 m²`) |
| `Cardinal-Direct A1` (`PackingSolver` + verifier Python) | 351 | `45.03` | Chỉ hơn ta **1 bộ** (`1.29 m²`) |
| **`sota_solver` mới (`sparrow + random`)** *(100% C++20 team tự viết)* | **350** | **`46.32`** | — |
| `sota_solver` cũ (`base`) | 347 | `47.17` | Kém ta **3 bộ** (`0.86 m²`) |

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
3. **Vấn đề lớn nhất còn lại:** `sota_solver` mới (tự viết 100%) đã đuổi sát nút `Cardinal-Direct A1` (`350 vs 351` bộ), nhưng vẫn thua xa **`Parent hybrid-fit` (`369` bộ, cách `19` bộ)**. Muốn vượt `369` bộ, cần cải tiến tiếp cách tách chồng lấn bên trong `Repair::move` của `sota_solver.cpp` (chuyển từ thử bước ngẫu nhiên sang trượt cạnh/tiếp xúc hình học kiểu `LS-DT`) và đo lại ở **120 giây (`C3`)**.
