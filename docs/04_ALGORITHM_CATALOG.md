# 04 — Danh mục thuật toán

| Engine | Cơ chế | Mạnh ở đâu | Hạn chế cần kiểm |
|---|---|---|---|
| D0 Contact construction | Chọn pose theo tiếp xúc | Seed nhanh | Tham lam, dễ kẹt |
| D1 Motif construction | Mẫu ghép, lặp, tách | Cấu trúc lặp | Mẫu cứng có thể che cơ hội |
| D2 Direct feasibility | PackingSolver cố định target | Exact quota, native mạnh | Cold restart, numerical certificate, target miss |
| D3 Strip packing | Nén dải rồi crop/repair | Hình học liên tục | Objective khác; lỗi/init/timeout đã quan sát |
| D4 Local repair | Blocker/deficit, tháo và chèn | Tận dụng seed | Có thể kẹt nếu neighborhood quá nhỏ |
| D5 Finite graph | Chọn vị trí cạnh tranh quota/xung đột | Sửa đồng thời nhiều vị trí | Graph build và search cost; finite scope |
| D6 Continuous | Move/rotation, ILS, grid | Linh hoạt góc và pose | Python hotspot, local optimum |

D0–D6 là entry point nghiên cứu, không phải 7 bước bắt buộc. D2 PackingSolver wrapper có các recipe phiên bản v0.5–v0.6.1 độc lập.

| Policy | Vai trò |
|---|---|
| E0 | Static schedule |
| E1 | Rule-based selection |
| E2 | Exploration/bandit |
| E3 | Offline learned action scoring |
| E4 | Per-instance online update |

E3/E4 từng dùng fallback nếu thiếu support; lợi thế WA chưa được chứng minh. Không diễn giải fallback là model đang học hiệu quả.

## Native PackingSolver

Tree search, direct trigonometry, automatic dispatch và geometry rotation domain khác nhau. A1 đã tách các yếu tố. Cardinal-direct dùng discrete 0/90/180/270 và direct trigonometry, không phải chứng minh mọi góc khác vô ích. Các flag parser nhận chưa bảo đảm engine được dispatch; xem native audit.

## Kế hoạch phát triển

A2: admission, warm start, persistent state, geometry/target, stagnation repair, native acceleration. A3: mathematical/geometry intelligence. A4: shared-state/LNS. A5: adaptive action selection. A6: composition và qualification.

[Construction/continuous](../research/r07/04_GLOBAL_CONSTRUCTION_AND_CONTINUOUS.md) · [Graph/repair](../research/r07/05_GRAPH_FINITE_AND_REPAIR.md) · [Adaptive/HPC](../research/r07/06_ADAPTIVE_INTELLIGENCE_AND_HPC.md) · [A1 prototype](../experiments/V061/A0-A1/PROTOTYPE_RESULTS.md)
