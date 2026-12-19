# Thiết kế A5 và A6 sau A3–A4

## A5 · Quyết định theo bằng chứng hành động

1. Giữ Cardinal-Direct A1 đóng băng và parent hybrid-fit làm đối chứng tĩnh. Với E1, thử lịch theo số lần miss cùng thời gian stagnation. Ghi số action đủ điều kiện và số action được chọn trong từng miền quota, đặc trưng hình, thời gian còn lại và loại source.
2. Tách mất thời gian dựng graph, thiếu ứng viên và verifier cutoff khỏi native miss. Các event này có hậu quả khác nhau. Score chỉ dùng verified gain và chi phí đã quan sát trong deadline.
3. Giữ mẫu đối chứng action thay thế, cùng source, seed, lease và loại core. Dùng cold, full, persistent và một đối chứng repair có bằng chứng để kiểm cơ chế phối hợp. Chỉ bật E3/E4 khi có độ phủ hành động và đánh giá độc lập trước E0/E1.
4. Với graph, cải thiện khả năng sinh ứng viên của loại thiếu trước khi nới pool. Thử cache quan hệ strict qua những action lặp đủ nhiều để trả chi phí dựng index. Giới hạn phạm vi chứng nhận theo snapshot, miền góc và phép thử.
5. Tách thời hạn tạo token khỏi thời hạn dọn Job. Thử phần dự phòng cleanup theo tail latency, đồng thời cho phép supervisor tiếp tục dọn trong thời gian an toàn còn lại của lượt. Proposal chỉ được tính khi cả token lẫn cleanup đạt gate. Replay ca 92 kiểm đồng thời quota, điểm phạt và khả năng trả incumbent cũ nếu cleanup đã được xác nhận. [Sổ sự cố](FAILURE_MODE_REGISTER.md)
6. Đo lại chẩn đoán trước khi cấp nhiều ngân sách cho warm hoặc blocker. Trong C3, 55/63 action warm blocker hết thời gian native và phần tăng ngoài Direct của arm dẫn đầu là một lần mở góc. Xét bộ chọn theo kiểu shape, đích và clearance để kiểm đúng trường hợp cần mở góc. Đối chứng dùng thời gian tương đương cho Direct và chỉ tính gain qua oracle. [C3](INTEGRATED_120S_RESULTS.md)
7. Mở rộng ablation `team-native` ở những layout nhiều chi tiết, giữ cùng binary và reserve trước khi thay admission. Đưa hybrid-fit của nhánh đội vào panel so với parent hybrid-fit và hybrid warm-angle. Ca `set_000326.json` đã xác nhận phục hồi quota trong một block, nên cần thêm ca và seed để đánh giá mức hỗ trợ. [Controlled replay](CONTROLLED_REPLAY.md)

## A6 · Qualification

1. Khóa cấu hình và chia rõ profile Windows Job, một P-core và throughput. Kiểm trên holdout giữ riêng ở cùng giới hạn và oracle cuối trước khi mở full1000.
2. Đối chiếu checker chính thức, giới hạn CPU/RAM, thời gian từ startup tới stdout và quyền dùng native backend. Tiếp tục lưu binary provenance và kế hoạch fallback Python.
3. Theo dõi WA theo strata, verified gains, certified gap, BKS gap và tail latency. BKS chỉ do harness đối chiếu sau lần chạy. Giữ comparator A1 và bộ ledger lỗi trong mọi báo cáo phát hành.
4. Thử cân bằng tải ở cấp block cho chiến dịch sau. Tại mốc 200/256 của C3, các slot còn lần lượt 8, 8, 8, 9, 6 và 17 lượt. Chỉ cấp lại block chưa bắt đầu sang P-core tương đương, ghi mask khi nhận block, rồi chạy mọi arm của block trên chính mask đó. C3 giữ nguyên cách gán theo lịch đã khóa.
