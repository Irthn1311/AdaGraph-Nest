# Điều kiện dùng learned policy

P5 là bộ ước lượng online có trạng thái riêng cho mỗi invocation. Nó xếp hạng theo số bộ đã xác minh trên thời gian chiếm dụng quan sát được. Action chưa chạy không sinh label. Timeout trước kỳ hạn, token không hợp lệ hoặc thiếu bằng chứng censoring được giữ riêng khỏi zero đã quan sát đủ horizon. Kết quả sau dispatch mới được cập nhật vào policy.

Ledger giữ menu, marginal propensity, tổng thời gian, gain, thời điểm gain, outcome và censoring. Công cụ `v064_results.py` đếm coverage theo policy, operator, source mode, target gap và horizon. Menu có propensities dương cho mọi option vẫn cần đủ quỹ quan sát và quan sát từ nhiều input mới đủ căn cứ học. P0–P4 là các đối chứng điều phối. P6 có đường lui tĩnh xác định.

Để đánh giá một model ở A6, cần chia theo input và dùng đủ nhóm hình học chưa dùng fit. Làm phép so policy trên cùng menu và lease. Nêu log overlap, positivity, calibration, censoring, inference cost và fallback rate. Tính kết quả cuối bằng số bộ, WA và penalty. Tên input và BKS chỉ phục vụ phân tích ledger. [Đánh giá policy](DECISION_POLICY_EVALUATION.md)
