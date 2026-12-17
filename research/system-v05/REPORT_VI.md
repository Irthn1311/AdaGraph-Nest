# AdaGraph-Nest v0.5 — Result-First Competitive Optimization

Sàng lọc và kiểm chứng dùng ngân sách ngoài thống nhất, cùng input và seed trong từng cặp. Điểm WA và số bộ lấy từ lần recheck độc lập trên đúng byte đầu ra. Tất cả giới hạn hình học và chứng minh được diễn giải trong mô hình tham chiếu R0.7.

Checkpoint v0.4 công khai `f089c4f`, implementation `177379f` và holdout `39fde17` được giữ lại. Commit tích hợp dùng cho holdout v0.5 là `ba630ae97360f7f06408279556d50966df4f6d84`. Kiểm thử ghi nhận `421 passed`. Có 720/721 lượt đạt đồng thời yêu cầu verifier, deadline và cleanup trong các phase v0.5. Nghiệm rỗng hợp lệ được tính trong tỷ lệ này và mang điểm 0 bộ. Tổng WA trong bảng gồm các lượt hợp lệ. Thắng/hòa/thua chỉ tính các cặp có hai đầu ra hợp lệ. Thời điểm gain đầu và cuối lấy trung vị trên các lượt có gain đã xác minh.

Exploratory performance gồm 661 lượt sàng lọc và đối chứng development, cùng các replay chẩn đoán có mục đích riêng. Validated performance trong chiến dịch gồm 24 lượt khóa cấu hình và đo trên holdout mới. Đơn vị diễn giải khả năng tổng quát hóa là job hoặc family.

## Checkpoint triển khai

| Hướng | Nhánh triển khai local | Checkpoint |
|---|---|---|
| S7 đối chứng | impl/v05-s7-external | d509213 |
| S7 cận và BKS | impl/v05-s7-bounds-bks | b2645cd |
| S7 dữ liệu | impl/v05-s7-data | 9458a64 |
| S8 chẩn đoán | impl/v05-s8-bottleneck | b5405d9 |
| S9 continuous | impl/v05-s9-opportunity | af4df71 |
| S10 policy | impl/v05-s10-action-policy | 511413f |
| S11 đo và khóa cấu hình | impl/v05-integration | ba630ae97360f7f06408279556d50966df4f6d84 |

## S7 · Đối chứng quốc tế và dữ liệu

Đường chạy PackingSolver trực tiếp có một track kiểm tra quota chính xác và một track knapsack ưu tiên giá trị diện tích. Sparrow nguyên bản và Spyrrow giải strip packing. Bố cục được cắt theo tấm và lọc theo quota trước khi chấm complete-kit. Sparrow bootstrap thực hiện các đích nhỏ ban đầu rồi cấp thời gian cho strip còn lại. Shadoks thử nhánh Python chỉ tịnh tiến của upstream và được báo cáo riêng theo miền dịch chuyển. [PackingSolver](https://fontanf.github.io/packingsolver/irregular.html) · [Sparrow](https://github.com/JeroenGar/sparrow/tree/v0.3.0) · [Shadoks](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.SoCG.2024.84)

Khảo sát NFP, ILS và guided local search xác định các hướng sinh contact pose và đổi vị trí khi xung đột kéo dài. Libnest2D là thư viện NFP có giấy phép LGPL-3.0. ILS phi tuyến và guided local search đã được đánh giá cho strip packing. GeoNest dùng hốc trống và blocker để chọn neighborhood, trên knapsack trong vật chứa tròn. Những kết quả đã công bố này nằm ngoài các bảng complete-kit ghép cặp. [Libnest2D](https://github.com/tamasmeszaros/libnest2d) · [ILS phi tuyến](https://doi.org/10.1016/j.disopt.2009.04.002) · [Guided local search](https://doi.org/10.1111/j.1475-3995.2009.00707.x) · [GeoNest](https://arxiv.org/abs/2609.38863)

Đã phân tích đủ 1.000 input huấn luyện chính thức và tính cận diện tích bằng số học có hướng. Census theo diện tích, số loại, số mảnh, circle/polygon, độ phức tạp và độ lõm là dữ liệu development. Thử nghiệm hiệu năng v0.5 đã đo 13 input chính thức riêng biệt trong các mẫu phân tầng, 6 input development ngoài và 2 input holdout mới. Các job từ cùng nguồn được nhóm lại trong đánh giá. Tập Tetrinest, Skylark và ORP đã quan sát được dùng làm dữ liệu đối chứng hoặc chẩn đoán lịch sử.

Repository của bộ training mô tả quota, góc xoay và khoảng cách hình học. Gói công bố chỉ dùng metadata và kết quả tổng hợp của bộ này. Bảng tương thích checker chính thức và quyền dùng backend trong môi trường chấm cần xác nhận từ ban tổ chức. [Tài liệu bộ training](https://github.com/miqua2308/ITHackathon)

### So sánh ghép cặp 120 giây trên development

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| d6-certified-ils | 3/3 | 36 | 12.624026 | 1/2/0 | 1.101 | 83.675 | 103.523 | 94.500 | 85.9 |
| d6-opportunity | 3/3 | 35 | 12.934162 | 1/1/1 | 0.996 | 57.867 | 103.519 | 94.891 | 86.3 |
| d6-policy-E2-context | 3/3 | 28 | 14.613365 | 0/1/2 | 1.003 | 38.935 | 103.590 | 91.969 | 81.4 |
| external-packing-knapsack | 3/3 | 2 | 21.300000 | 0/1/2 | 112.217 | 112.217 | 112.176 | 107.359 | 719.4 |
| external-sparrow-bootstrap | 3/3 | 6 | 20.256156 | 0/1/2 | 28.065 | 28.065 | 112.526 | 108.344 | 76.6 |
| external-spyrrow-strip | 3/3 | 25 | 15.052027 | 0/1/2 | 113.690 | 113.690 | 113.710 | 107.781 | 147.4 |
| v04-ils-cold | 3/3 | 31 | 13.781308 | 0/1/2 | 1.093 | 28.108 | 103.549 | 95.188 | 82.5 |
| v04-ils-warm | 3/3 | 35 | 12.835813 | 0/3/0 | 1.043 | 67.476 | 103.553 | 94.594 | 85.4 |
| v04-static-cold | 3/3 | 21 | 16.390917 | 0/1/2 | 1.537 | 33.563 | 103.645 | 95.828 | 135.5 |

| Cấu hình | Lượt có receipt | Process native (s) | Adapter ghi nhận (s) | Verify nội bộ (s) | Số lượt proposal nhiều bộ hơn đầu ra | Snapshot phục hồi |
|---|---:|---:|---:|---:|---:|---:|
| external-packing-knapsack | 3 | 111.697 | 0.050 | 0.306 | 0 | 1 |
| external-sparrow-bootstrap | 3 | 111.164 | 0.325 | — | — | 0 |
| external-spyrrow-strip | 3 | 111.626 | 0.191 | 1.498 | 0 | 0 |
| v04-static-cold | 3 | 18.876 | — | — | — | 0 |

Đối chứng bổ sung PackingSolver tăng quota trên tấm cố định, dùng cùng ba input và seed. Mỗi lần gọi native giải trực tiếp một đích complete-kit. Quy trình này được khóa trước holdout và không tham gia chọn arm.

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| external-packing-ladder | 3/3 | 48 | 9.394147 | 2/1/0 | 1.214 | 75.748 | 116.923 | 109.906 | 100.4 |
| v04-ils-warm | 3/3 | 35 | 12.835813 | 0/3/0 | 1.046 | 66.700 | 103.556 | 94.734 | 84.2 |

| Cấu hình | Lượt có receipt | Process native (s) | Adapter ghi nhận (s) | Verify nội bộ (s) | Số lượt proposal nhiều bộ hơn đầu ra | Snapshot phục hồi |
|---|---:|---:|---:|---:|---:|---:|
| external-packing-ladder | 3 | 55.064 | 2.672 | 3.168 | 1 | 0 |

PackingSolver theo quota đạt 48 bộ, WA 9.394147 m² và thắng/hòa/thua 2/1/0 trước v0.4 warm. Đây là đối chứng cho bài toán complete-kit trên tấm cố định với lịch quota và chi phí xác minh nằm trong ngân sách. Track này cần một đợt khóa và kiểm chứng độc lập riêng trước khi dùng để thay cấu hình đã kiểm chứng.

### Chạy lại đối chứng native ở 14 giây

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D3-retained-slack | 16/16 | 0 | 144.000000 | 0/0/16 | — | — | 9.210 | 7.070 | — |
| external-packing-knapsack | 16/16 | 14 | 137.949609 | 0/0/16 | 12.643 | 12.643 | 12.130 | 10.180 | — |
| external-sparrow-bootstrap | 16/16 | 16 | 137.939973 | 0/0/16 | 3.226 | 3.226 | 11.205 | 9.391 | — |
| external-sparrow-strip | 16/16 | 5 | 141.321627 | 0/0/16 | 11.665 | 11.665 | 11.027 | 9.469 | — |
| external-spyrrow-strip | 16/16 | 28 | 123.665711 | 0/6/10 | 12.667 | 12.667 | 12.496 | 10.297 | — |
| v04-ils-warm | 16/16 | 82 | 97.859309 | 0/16/0 | 1.407 | 6.289 | 9.590 | 6.742 | — |

Lượt nguyên thủy ở 14 giây vẫn có ledger riêng. Khi PackingSolver bị dừng trong lúc ghi đè, chứng thư có thể bị cắt. Lượt native-replay giữ snapshot JSON hoàn chỉnh gần nhất và điều chỉnh thời gian cho khởi tạo Spyrrow. Mỗi snapshot phục hồi vẫn phải qua recheck. Bảng thời gian ghi trung vị tại các điểm đo có receipt. Cột proposal cho biết số lượt có dự kiến nhiều bộ hơn output cuối đã được xác minh.

| Cấu hình | Lượt có receipt | Process native (s) | Adapter ghi nhận (s) | Verify nội bộ (s) | Số lượt proposal nhiều bộ hơn đầu ra | Snapshot phục hồi |
|---|---:|---:|---:|---:|---:|---:|
| D3-retained-slack | 16 | 7.546 | — | — | — | 0 |
| external-packing-knapsack | 16 | 11.358 | 0.108 | 0.831 | 3 | 3 |
| external-sparrow-bootstrap | 14 | 8.997 | 1.210 | — | — | 0 |
| external-sparrow-strip | 16 | 9.567 | 1.093 | — | — | 0 |
| external-spyrrow-strip | 16 | 10.677 | 0.211 | 1.778 | 3 | 0 |

Màn đầu ghi một lỗi thoát ở worker D3 trong lát cuối. Outer Job Object đã xác nhận thu hồi process. Bản tích hợp bỏ qua dispatch native khi ngân sách không đủ cho một giây tìm kiếm cùng khởi tạo và thu hồi. Suite kiểm tra riêng trường hợp skip và trường hợp một child đã chạy rồi bị thu hồi đúng hạn.

### Quota cố định và track chỉ tịnh tiến

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| d6-ils-fixed | 4/4 | 8 | 33.438361 | 1/3/0 | 1.320 | 1.320 | 1.339 | 0.875 | — |
| packing-fixed-direct | 4/4 | 8 | 33.438361 | 1/3/0 | 1.703 | 1.703 | 1.728 | 1.320 | — |
| packing-fixed-integrated | 4/4 | 6 | 34.058632 | 0/4/0 | 2.525 | 2.525 | 2.492 | 1.859 | — |
| packing-fixed-slack | 4/4 | 8 | 33.438361 | 1/3/0 | 2.181 | 2.181 | 2.200 | 1.656 | — |

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| shadoks-python-translation-only | 8/8 | 0 | 72.000000 | 0/0/8 | — | — | 11.214 | 9.477 | — |
| v04-ils-warm | 8/8 | 73 | 52.370289 | 0/8/0 | 1.267 | 8.100 | 9.541 | 6.359 | — |

Feasibility đích 2 dùng cùng quota để làm rõ chi phí adapter và kiểm tra biên. Spyrrow trực tiếp và D3 tích hợp có lịch tìm và cách cắt strip khác nhau. Kết quả giúp định vị vấn đề trên đường chạy end-to-end. Kết quả Shadoks có phạm vi nhánh Python dịch chuyển. Nhánh ILP CPLEX được đề cập trong bài báo nằm ngoài track này.

### BKS và cận

Chỉ mục BKS tham chiếu 33 capsule đã kiểm tra lại trên 26 input đã đo, trong đó 1 input có chứng minh tối ưu trong mô hình cục bộ. BKS-120s, BKS-long và chứng nhận tối ưu lưu theo các tier riêng. Nghiệm và bằng chứng theo từng input chỉ dùng cho nghiên cứu. Mục tiêu tối ưu toàn cục cần nghiệm đã xác minh chạm cận có chứng nhận. Cận từ candidate pool có phạm vi hữu hạn theo revision và miền ứng viên.

### Lượt BKS-long ngoài ngân sách thi

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| d6-certified-ils | 1/1 | 13 | 4.520142 | — | 1.368 | 71.144 | 162.095 | 150.297 | 81.9 |
| external-spyrrow-strip | 1/1 | 0 | 9.000000 | — | — | — | 175.019 | 169.203 | 227.0 |

## S8 · Chẩn đoán nút thắt

ORP có 4 bộ đã xác minh. Cận diện tích 5 được siết xuống 4 bằng chiếu tâm các đĩa cùng bán kính trong tấm. Đích 5 vì vậy bị loại trong mô hình R0.7. Skylark cần thêm chứng cứ về khả năng đạt đích 5. Cơ chế S8 phân tích sức chứa quota, các cắt min-cut, thành phần liên thông mạnh của mạng dư và khả năng giải phóng blocker theo source đã xác minh. Script replay ghi riêng sinh ứng viên, dựng graph, chẩn đoán, tìm kiếm D4/D5 và verifier. Các lần dựng hết hạn được chạy lại với mẫu phân tầng tối đa 80 ứng viên trên cùng nguồn và đích. Phạm vi bằng chứng của pool nhỏ được giữ riêng. Handoff chỉ dùng chẩn đoán liên kết với đúng byte nguồn và đích.

### ORP đã quan sát · Ablation cận 120 giây

Hai arm giữ nguyên code, seed, lát tìm kiếm, sharing và ngân sách ngoài. Arm certified bật cận chiếu đĩa. Wall trung vị đo được là 103.549 giây với cận cũ và 2.986 giây với cận chiếu. Lượt replay này diễn ra ngoài quá trình chọn cấu hình và ngoài holdout mới.

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| d6-ils-certified | 2/2 | 8 | 5.508399 | 0/2/0 | 0.935 | 2.953 | 2.986 | 1.906 | 72.3 |
| d6-ils-current | 2/2 | 8 | 5.508399 | 0/2/0 | 0.897 | 2.955 | 103.549 | 96.703 | 72.5 |

| Replay | Trạng thái | Đích | Cận | Pool | Dựng (s) | Chẩn đoán (s) | Kết luận hữu hạn | D4/D5 |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 1 | finite_sample_study | 5 | 6 | 80 | 4.249 | 0.208 | clique_capacity_shortage | UNSAT / UNSAT |
| 2 | build_timeout | 5 | 6 | 672 | 9.010 | — | — | — |
| 3 | model_excludes_target | 5 | 4 | — | — | — | — | — |
| 4 | finite_sample_study | 19 | 41 | 80 | 1.500 | 0.002 | old_release_budget_shortage | UNKNOWN / UNSAT |
| 5 | build_timeout | 19 | 41 | 6240 | 9.012 | — | — | — |
| 6 | finite_study | 3 | 3 | 768 | 1.053 | 0.003 | exact_old_blockers | UNSAT / UNSAT |
| 7 | finite_sample_study | 16 | 28 | 80 | 1.529 | 0.002 | old_release_budget_shortage | UNSAT / UNSAT |
| 8 | build_timeout | 16 | 28 | 4608 | 9.017 | — | — | — |

## S9 · Ablation cơ chế D6

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| d6-certified-ils | 16/16 | 95 | 102.049053 | 1/15/0 | 1.219 | 6.482 | 8.054 | 5.992 | — |
| d6-combined | 16/16 | 81 | 106.023023 | 1/10/5 | 1.236 | 6.103 | 8.063 | 5.648 | — |
| d6-guided | 16/16 | 88 | 106.759865 | 0/14/2 | 1.233 | 6.325 | 8.065 | 5.688 | — |
| d6-opportunity | 16/16 | 94 | 104.899053 | 1/14/1 | 1.220 | 6.565 | 8.059 | 5.750 | — |
| d6-restart | 16/16 | 94 | 104.899053 | 1/14/1 | 1.200 | 6.409 | 8.068 | 5.836 | — |
| v04-d6-base | 16/16 | 66 | 113.443495 | 0/5/11 | 1.289 | 5.989 | 8.106 | 6.086 | — |
| v04-ils-cold | 16/16 | 95 | 102.049053 | 1/15/0 | 1.291 | 7.186 | 8.110 | 5.828 | — |
| v04-ils-warm | 16/16 | 92 | 102.979459 | 0/16/0 | 1.242 | 6.294 | 8.117 | 5.914 | — |
| v04-static-cold | 16/16 | 43 | 120.521483 | 0/3/13 | 1.894 | 6.448 | 8.132 | 6.516 | — |

Bốn biến thể lần lượt thử bảo toàn cơ hội đặt mảnh, ưu tiên blocker từ xung đột proxy, restart theo trạng thái và tổ hợp. Các probe cơ hội là hộp ứng viên lấy mẫu, được dùng để xếp thứ tự thao tác. Probe xét tối đa bốn mảnh thiếu và chỉ chạy khi layout có tối đa 128 pose. Các lượt lớn vượt ngưỡng này không tạo bằng chứng trực tiếp về lookahead. Tính hợp lệ vẫn dựa vào hình học đầy đủ ở bước kiểm tra. Màn thứ hai dùng các input mới xếp theo cận diện tích và độ lõm, có bật profiler cho tất cả arm.

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| d6-certified-ils | 4/4 | 26 | 25.732066 | 0/4/0 | 1.438 | 7.145 | 10.270 | 7.438 | — |
| d6-opportunity | 4/4 | 26 | 25.732066 | 0/4/0 | 1.403 | 7.165 | 10.265 | 7.508 | — |
| d6-restart | 4/4 | 26 | 25.732066 | 0/4/0 | 1.341 | 7.239 | 10.261 | 7.539 | — |
| v04-ils-warm | 4/4 | 26 | 25.732066 | 0/4/0 | 1.391 | 7.264 | 10.318 | 7.547 | — |

Các thời lượng sau là trung vị theo receipt. Search worker bao gồm các phần con của D6.

| Cấu hình | Lượt có profile | Search worker (s) | Dựng layout (s) | Opportunity lookahead (s) | Verification drain (s) |
|---|---:|---:|---:|---:|---:|
| d6-certified-ils | 4 | 0.126 | 0.011 | — | 0.499 |
| d6-opportunity | 4 | 0.125 | 0.010 | 0.005 | 0.503 |
| d6-restart | 4 | 0.126 | 0.010 | — | 0.505 |
| v04-ils-warm | 4 | 0.124 | 0.012 | — | 0.501 |

## S10 · Điều phối thích nghi

E2 ghi xác suất chọn trên menu hợp lệ, variant, source, thời gian thực tế, gain và censoring. Mô hình offline học hazard trên các nhóm development tách cohort hiệu chuẩn. E4 cập nhật tham số có chặn trong invocation và reset khi bắt đầu input khác. Menu hai variant dùng cùng target, source và slice giữa các lựa chọn. Menu rộng giữ đối chứng cố định và rule-based cùng ngân sách.

D6 chiếm phần lớn lượt chọn trong trace của menu rộng. Đợt thu thập bổ sung khóa engine D1, D2 hoặc D3 để tăng exposure trên development. Các trace bổ sung nằm ngoài artifact E3/E4 đã khóa.

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| coverage-D1 | 4/4 | 5 | 29.467946 | — | 1.838 | 2.174 | 12.366 | 11.508 | — |
| coverage-D2 | 4/4 | 8 | 28.832586 | — | 5.001 | 9.773 | 12.259 | 9.734 | — |
| coverage-D3 | 4/4 | 1 | 33.150003 | — | 3.480 | 3.480 | 11.939 | 10.625 | — |

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E0-context | 8/8 | 28 | 50.573851 | 0/8/0 | 1.266 | 4.339 | 8.776 | 6.219 | — |
| E0-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.233 | 3.849 | 8.765 | 6.531 | — |
| E1-context | 8/8 | 27 | 50.995071 | 0/7/1 | 1.206 | 4.223 | 8.816 | 6.430 | — |
| E1-guided | 8/8 | 24 | 49.816096 | 1/3/4 | 1.251 | 5.566 | 8.799 | 6.484 | — |
| E1-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.235 | 4.164 | 8.794 | 6.250 | — |
| E2-context | 8/8 | 31 | 42.030780 | 4/3/1 | 1.273 | 5.889 | 8.826 | 6.477 | — |
| E2-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.323 | 4.763 | 8.775 | 6.219 | — |
| E3-context | 8/8 | 26 | 51.416290 | 0/6/2 | 1.274 | 4.138 | 8.849 | 6.367 | — |
| E3-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.182 | 3.709 | 8.760 | 6.617 | — |
| E4-context | 8/8 | 26 | 51.416290 | 0/6/2 | 1.273 | 4.069 | 8.808 | 6.648 | — |
| E4-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.312 | 5.494 | 8.784 | 6.297 | — |
| v04-ils-warm | 8/8 | 28 | 50.573851 | 0/8/0 | 1.345 | 3.853 | 8.834 | 6.586 | — |

### So cặp riêng trong menu chỉ đổi variant

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E0-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.233 | 3.849 | 8.765 | 6.531 | — |
| E1-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.235 | 4.164 | 8.794 | 6.250 | — |
| E2-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.323 | 4.763 | 8.775 | 6.219 | — |
| E3-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.182 | 3.709 | 8.760 | 6.617 | — |
| E4-pair | 8/8 | 28 | 50.573851 | 0/8/0 | 1.312 | 5.494 | 8.784 | 6.297 | — |

Lượt bổ sung khóa trước holdout dùng lát 1,75 giây, nơi cả ILS và guided có support huấn luyện cho đích tăng một bộ ở chế độ cold và warm cùng engine. Lượt này khảo sát development và đứng ngoài quá trình chọn arm để kiểm chứng.

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E0-supported-pair | 8/8 | 28 | 50.587704 | 0/8/0 | 1.006 | 3.955 | 8.613 | 6.742 | — |
| E1-supported-pair | 8/8 | 28 | 50.587704 | 0/8/0 | 0.995 | 3.962 | 8.726 | 6.766 | — |
| E3-supported-pair | 8/8 | 28 | 50.587704 | 0/8/0 | 1.036 | 3.946 | 8.733 | 6.906 | — |
| E4-supported-pair | 8/8 | 28 | 50.587704 | 0/8/0 | 1.001 | 3.959 | 8.734 | 6.938 | — |

Artifact offline `agn.r07.e3.v3` có SHA-256 `020c489f9fcb9722eb717ed4ee130fc0751834ad23c7d6adc0912c267a561011`. Các kết quả hiệu chuẩn, số action có support và fallback được ghi trong aggregate công khai. Một policy được gắn E3 hoặc E4 có thể dùng E1 trong các dispatch thiếu support của menu.

Trên cohort dùng để hiệu chuẩn, NLL survival trước và sau hiệu chỉnh lần lượt là 1.4229 và 0.7752. Bảng mốc thời gian chỉ dùng nhãn còn quan sát được ở những action có support. Đây là chẩn đoán trên cohort hiệu chuẩn.

| Mốc (s) | Quan sát có support | Gain | Xác suất dự báo trung bình | Brier trên nhãn quan sát |
|---:|---:|---:|---:|---:|
| 1.0 | 70 | 17 | 0.0888 | 0.1938 |
| 2.0 | 46 | 18 | 0.4725 | 0.1968 |
| 3.0 | 12 | 6 | 0.5816 | 0.2531 |
| 4.0 | 0 | 0 | — | — |

- E3-context dùng điểm học cho 0 dispatch, fallback 44 dispatch (100.0%). Trung vị thời gian tính quyết định 0.000195 giây.

- E3-pair dùng điểm học cho 2 dispatch, fallback 34 dispatch (94.4%). Trung vị thời gian tính quyết định 0.000104 giây.

- E4-context dùng điểm học cho 0 dispatch, fallback 44 dispatch (100.0%). Trung vị thời gian tính quyết định 0.000189 giây.

- E4-pair dùng điểm học cho 3 dispatch, fallback 33 dispatch (91.7%). Trung vị thời gian tính quyết định 0.000112 giây.

- E3-supported-pair dùng điểm học cho 48 dispatch, fallback 9 dispatch (15.8%). Trung vị thời gian tính quyết định 0.000155 giây.

- E4-supported-pair dùng điểm học cho 48 dispatch, fallback 10 dispatch (17.2%). Trung vị thời gian tính quyết định 0.000156 giây.

## S11 · Frozen validation

Khóa trước khi chạy với SHA-256 `cc30a04e387cca0032ffc648f88c964361aef0a9fc208a6f2324e28933e6f49f`. Hai nguồn độc lập là giá đỡ cột sắc ký và ghế CNC Regaliz. Hồ sơ tập ghi mức độc lập theo job và family. Thắng/hòa/thua ghép theo ca và seed. Aggregate báo cáo chênh lệch WA theo nhóm và độ nhạy khi bỏ từng nhóm. Với hai nhóm, các khoảng độ nhạy này chỉ có giá trị mô tả.

### 30 giây

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| d6-certified-ils | 4/4 | 11 | 23.351471 | 0/4/0 | 2.250 | 5.105 | 20.230 | 18.227 | 79.5 |
| external-spyrrow-strip | 4/4 | 0 | 36.000000 | 0/0/4 | — | — | 24.647 | 23.508 | 143.9 |
| v04-ils-warm | 4/4 | 11 | 23.351471 | 0/4/0 | 2.222 | 5.106 | 20.260 | 18.477 | 79.1 |

### 120 giây

| Cấu hình | Hợp lệ | Bộ | WA (m²) | Thắng/Hòa/Thua | Gain đầu (s) | Gain cuối (s) | Wall (s) | CPU (s) | RAM cây peak (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| d6-certified-ils | 4/4 | 12 | 22.579414 | 0/4/0 | 2.169 | 10.786 | 103.541 | 96.383 | 79.4 |
| external-spyrrow-strip | 4/4 | 0 | 36.000000 | 0/0/4 | — | — | 112.026 | 108.453 | 204.7 |
| v04-ils-warm | 4/4 | 12 | 22.579414 | 0/4/0 | 2.350 | 10.916 | 103.585 | 96.398 | 79.5 |

Ở đối chứng native, số bộ và WA là điểm của cả đường chạy, gồm backend, projection, deadline và xác minh. Receipt tách timeout native khỏi lỗi projection để định vị từng fallback.

| Cấu hình | Lượt có receipt | Process native (s) | Adapter ghi nhận (s) | Verify nội bộ (s) | Số lượt proposal nhiều bộ hơn đầu ra | Snapshot phục hồi |
|---|---:|---:|---:|---:|---:|---:|
| external-spyrrow-strip | 4 | 111.640 | 0.151 | — | — | 0 |

Cận và BKS dưới đây có phạm vi R0.7. BKS có thể bao gồm nghiệm từ arm hoặc seed khác trong cùng cohort.

| Cấu hình | Lượt hợp lệ | Lượt chạm cận có chứng nhận | Tổng thiếu bộ so với cận | Tổng thiếu bộ so với BKS-120s |
|---|---:|---:|---:|---:|
| d6-certified-ils | 4 | 0 | 16 | 0 |
| external-spyrrow-strip | 4 | 0 | 28 | 12 |
| v04-ils-warm | 4 | 0 | 16 | 0 |

Cấu hình dự thi sơ bộ trong nhóm AdaGraph là `d6-certified-ils`. Tiêu chí chọn yêu cầu mọi lượt 120 giây hợp lệ, ưu tiên tổng WA thấp. Khi WA bằng nhau, xét chuỗi gain ghép cặp theo các mốc 120, 90, 60, 30, 20, 10, 5 và 2 giây, rồi xét wall time trung vị. Wall trung vị của cấu hình này là 103.541 giây. Đây là lựa chọn trên hai nhóm holdout mới với hai seed. Phạm vi chứng cứ phù hợp với so sánh có kiểm soát trên cohort này. Cần thêm job độc lập để ước lượng khả năng tổng quát hóa rộng.

Holdout 120 giây của cấu hình đề xuất còn tối thiểu 16.429 giây trước deadline ngoài. Có 12 mẫu drain, p95 1.853 giây và cực đại 1.853 giây. Các mẫu này mô tả tail quan sát được trên cohort đã chạy.

```text
--anytime --policy E0 --action-seconds 7.5 --sharing own --engine D6 --d6-variant ils --bound-profile certified
```

## Việc mở cho v0.6

Kiểm chứng PackingSolver theo quota trên job chưa quan sát, đối chiếu giới hạn deadline khi đưa vào đường chạy dự thi và thử kết hợp với D6. Mở rộng số job gần miền thi với 120 giây, thử thêm đường native có thể xuất incumbent giữa chừng, và phân tích chênh lệch theo loại hình học. Trên các ca còn gap như Skylark, tách giá trị của thêm ứng viên, nhả blocker và đổi nguồn bằng replay. Một thử nghiệm tiếp theo có thể lưu các bố cục đồng điểm bằng admission riêng để đo cơ hội hình học của chúng. Tăng support của những quyết định có thể tạo thêm kit, rồi kiểm tra giá trị bổ sung của E4 trên cùng menu. Đối chiếu backend dùng cho nộp thi và phép chấm với môi trường chính thức khi có quyền truy cập.

[Hướng dẫn tái lập](PUBLIC_REPRODUCE.md)
