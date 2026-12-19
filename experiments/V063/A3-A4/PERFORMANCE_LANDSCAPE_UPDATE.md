# Performance landscape A3–A4

| Pha | Input | Strata | Đã đo ở A1 hoặc B2 | Ngoài hai panel A1/B2 |
|---|---:|---:|---:|---:|
| C1 | 15 | 9 | 15 | 0 |
| C2 | 20 | 10 | 11 | 9 |
| C3 | 32 | 10 | 16 | 16 |

Exposure A1 tính các input có lượt fresh 120 giây đã lập chỉ mục ở A1. Exposure B2 tính panel A2 ghép cặp 120 giây. Nhóm ngoài hai panel vẫn thuộc development và có thể đã xuất hiện trong chẩn đoán khác. Registry phân tầng theo diện tích kit và độ phức tạp hình học. [Nguồn và lý do chọn ca](CASE_REGISTRY.json)

## Đọc kết quả

- Giữ số bộ, WA, thời gian tới gain và thời gian stagnation trên cùng block. Với score terminal của lượt hạ tầng hoặc solver thất bại, áp đúng WA cả tấm.
- `gap_certified_kits` là cận chứng nhận trừ quota đã verify. Chỉ cận và witness cùng mô hình mới cho phép gọi tối ưu.
- `gap_prior_bks_kits` so với BKS đã khóa trước phase. Số âm biểu thị một kết quả vượt witness cũ. `gap_updated_bks_kits` tính sau khi nhận witness mới qua external recheck. Tier 120 giây fresh, ≤120 giây và >120 giây được giữ riêng.
- C1 có source từ archive nên dùng để so giá trị hành động trên snapshot. Nó không cung cấp witness anytime mới cho BKS. C5 >120 giây đo headroom với một lần chạy riêng.

Trên C2 admission, lợi ích ở 30 giây tập trung ở 9/20 input và 11 input giữ nguyên quota. Trên C3 120 giây, hybrid warm-angle giảm tổng WA ở cả 10 strata. Hai nhóm `area-q1` chiếm 30,562472 m² trong mức giảm 58,386067 m². Mức thay đổi phản ánh cả số bộ và diện tích mỗi bộ trong từng ca. C3 có hai seed trên mỗi input và giữ nguyên nhóm exposure. [Điểm theo từng lượt](EXPERIMENT_LEDGER/results.csv) · [Tổng hợp theo strata](EXPERIMENT_LEDGER/matched-summary.json)

## C5 · Khoảng cải thiện trong fresh 300 giây

Sáu ca chẩn đoán dùng seed `306351`. Cả 12 lượt qua oracle. Hybrid warm-angle đạt 162 bộ, WA 10,872290 m². Cardinal-Direct A1 đạt 114 bộ, WA 21,599367 m². Challenger thắng năm ca và hòa một.

| Input | Bộ A1 | Time-to-best A1 | Bộ hybrid warm-angle | Time-to-best hybrid |
|---|---:|---:|---:|---:|
| set_000326.json | 22 | 293,615 s | 34 | 127,516 s |
| set_000382.json | 25 | 287,072 s | 35 | 42,358 s |
| set_000409.json | 26 | 279,960 s | 38 | 46,025 s |
| set_000545.json | 15 | 77,847 s | 15 | 12,434 s |
| set_000755.json | 17 | 277,930 s | 30 | 57,574 s |
| set_000855.json | 9 | 63,243 s | 10 | 145,418 s |

A1 ghi thêm gain sau giây 120 ở bốn trong sáu ca. Hybrid warm-angle có hai ca tăng sau mốc đó là `set_000326.json` và `set_000855.json`. Cả hai arm giữ mức 15 bộ trên `set_000545.json` dù kéo dài tới 300 giây. Các lượt này đo headroom nghiên cứu. Sổ BKS giữ riêng nghiệm cuối của lượt 300 giây và nghiệm của fresh 120 giây. [Đường cong incumbent](EXPERIMENT_LEDGER/gain-curves.png) · [Điểm từng lượt](EXPERIMENT_LEDGER/results.csv)

## Khoảng cách tới nghiệm đã quan sát

Sổ C0–C5 ghi 16 BKS fresh 120 giây mới hoặc cải thiện trên 44 input đã khóa. Tier trên 120 giây có 15 witness và 3 BKS mới hoặc cải thiện. Trên các lượt hợp lệ C3, hybrid warm-angle cách BKS 120 giây cập nhật trung vị 0 và tối đa 1 bộ. A1 cách trung vị 1 và tối đa 19 bộ. Gap tới cận chứng nhận là phép so riêng. [Sổ BKS tổng hợp](EXPERIMENT_LEDGER/matched-summary.json)
