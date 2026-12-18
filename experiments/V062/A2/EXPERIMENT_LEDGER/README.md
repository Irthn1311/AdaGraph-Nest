# Sổ thực nghiệm ADA-DO-02

Đọc `results.csv` theo tên input official, phase, thuật toán, seed, ngân sách ngoài, số bộ, khoảng WA, wall time và trạng thái. Ledger gốc, manifest, SQLite, token và candidate lưu cục bộ. Bảng xuất được tạo từ các lượt đã đóng, giữ cả ca lỗi và zero-kit được xác minh. Công thức phạt dùng diện tích cả tấm theo contract R0.7.

| Loại bằng chứng | Vai trò |
|---|---|
| Tệp điểm từng input | Bảng đối chiếu kết quả A2 ghép cặp. Metadata và hash kỹ thuật lưu tự động ở sổ cục bộ. |
| Tổng hợp theo pha | Trạng thái valid, chiến thắng/hoà/thua, WA chính xác, thời gian và tài nguyên trong từng phạm vi. |
| BKS | Best-known theo tier ngân sách ngoài, ràng buộc final ledger, candidate và token verifier. Bản thô ở local; solver không đọc BKS. |
| Hậu kiểm | Chỉ phục vụ chẩn đoán các proposal bị cắt hoặc kiểm định lặp. Điểm gốc giữ nguyên. |

Ví dụ chạy lại bảng lịch sử bằng tên file gốc từ dữ liệu có quyền truy cập. [Hướng dẫn team](../../../../docs/07_EXPERIMENT_GUIDE.md#tên-input-và-kết-quả-dễ-đọc) · [Bảng A0–A1](../../../V061/A0-A1/team-readable/BENCHMARK_RESULTS.csv)
