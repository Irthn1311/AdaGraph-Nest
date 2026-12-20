# Bằng chứng A5

`results.csv` giữ tên input chính thức, arm, seed, budget, số bộ, WA, wall time, status, deadline và cleanup. D0 ban đầu và D0 qualified là hai panel độc lập. D1 ghi thêm số bộ được cấp từ witness và phần tăng mới. Tổng số bộ trên D1 chứa cả quota của witness và chỉ dùng cho đối chiếu conditioned.

`benchmark-recipes.json` ghi cấu hình, pin backend và danh sách input được phép công bố. `d1-retention.csv` và `d1-retention-summary.json` ghi pose-count và trạng thái import từ evidence đã bind. `opportunity-aggregate.json` là đối chiếu action C3 và các pha liên quan từ A3–A4. [Khung tái lập](../ADAPTIVE_PORTFOLIO_DESIGN.md)

Giữ thư mục raw tại workspace private. Để tái lập xuất bảng, chạy `scripts/r07/v064_results.py` với một tham số `--phase LABEL=DIRECTORY` cho mỗi pha đã đóng. Công cụ đối chiếu R0 SQLite và repo provenance, xuất bảng công khai và overlay BKS private. `scripts/r07/v064_retention.py` xuất phần D1 sau khi đối chiếu witness, receipt và token recheck.

`team-move-diagnostic.csv` thuộc probe E19 riêng. Chỉ so ghép cặp hai arm trong bảng này. Kết quả không đưa vào bảng điểm D3, BKS overlay hay xếp hạng candidate.

`d3-results.csv` là bảng kết quả D3 xuất ngay khi chạy xong. Bảng tổng hợp cuối chiến dịch cũng chứa các lượt này và thêm cột provenance.
