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

Trên C2 admission, lợi ích ở 30 giây tập trung ở 9/20 input, trong khi 11 input giữ nguyên quota. A3–A4 giữ dữ liệu từng input và từng strata để đánh giá liệu lợi ích này còn lại tại 120 giây. [Điểm theo từng lượt](EXPERIMENT_LEDGER/results.csv) · [Tổng hợp theo strata](EXPERIMENT_LEDGER/matched-summary.json)
