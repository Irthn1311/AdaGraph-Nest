# ADA-DO-02 · A2 · AdaGraph-Nest v0.6.2

## Kết quả đã đối chiếu

- **Native verifier** giữ nguyên parser, quota, fit, clearance và WA của Python reference. C++ chỉ kết luận nhanh khi chứng minh khoảng cách đủ an toàn; trường hợp chưa chắc chuyển sang exact. Trên 10 layout development, trung vị tăng tốc là **4,98×** trong verify candidate và **4,20×** tính cả vòng đời mới của tiến trình verifier. Kết quả hai đường khớp trên toàn bộ replay đã đo. Đây là hiệu năng của verifier độc lập. [Correctness](NATIVE_VERIFIER_PARITY.md) · [Performance](NATIVE_VERIFIER_PERFORMANCE.md)
- **Admission một lần** thắng **9, hòa 3** trước adapter + coordinator trên 12 ca ở 30 giây. Tổng bộ tăng **71 → 83**, WA giảm **82,386992 → 78,008332 m²**. Verifier được gọi ít hơn nhưng số timeout tăng. Nút thắt chuyển sang khả năng cấp đủ thời gian cho nhiều đề xuất hơn. [Số liệu admission](VERIFIER_OPTIMIZATION.md)
- **Warm start** chạy native cùng binary cho cold và seed có thể di chuyển. Năm arm đều đạt **8/8** target development trong conditioned study. Full giữ **1.254/1.270** pose đã yêu cầu tại khởi tạo. Trung vị thời gian tới verifier xác nhận giảm **6,682 → 6,198 giây** so với cold trên mẫu này. Hai chế độ persistent/restart trong pilot thường kết thúc ngay slice đầu. [Warm start](WARM_START_RESULTS.md) · [Persistence](PERSISTENT_SEARCH_RESULTS.md)
- **D6 batch broadphase** xử lý cùng 796 cặp với microbenchmark nhanh **7,20×**. Hai bố cục thử ở đích tiếp theo vẫn chưa sinh nghiệm qua verifier. Repair frontier có nghiệm tổng hợp dương; đối chiếu layout thực bộc lộ chênh giữa hình học wire đã xác minh và hình học strict của pool. [Kernel](KERNEL_ACCELERATION_RESULTS.md) · [Repair](STAGNATION_REPAIR_RESULTS.md)

## Phép so về chất lượng và thời gian

B1 có **156/156** đầu ra hợp lệ ở 30 giây. Trong nhóm biến thể target, near-bound có tổng WA thấp nhất trong cùng wrapper. B2 giữ near-bound và near-bound + cache cùng ba đối chứng đã khóa. B2 dùng 24 ca development, gồm 16 ca chưa xuất hiện trong các lượt A1 đã lập chỉ mục. Các arm trong mỗi block chạy cùng physical P mask. Holdout giữ riêng và full1000 tiếp tục tạm hoãn. [Thiết kế ghép cặp](INTEGRATION_ABLATION.md) · [Danh mục ca](CASE_REGISTRY.json)

| B2 · 120 giây | Bộ | WA (m²) |
|---|---:|---:|
| Cardinal-Direct A1 | **482** | **45,819171** |
| A2 near-bound | 481 | 46,023524 |
| A2 near-bound + cache | 480 | 46,235608 |
| Quota Ladder v0.5 | 423 | 62,484170 |
| Packing v0.6 bound + orthogonal | 397 | 71,290527 |

**Giữ Cardinal-Direct A1 làm mặc định tham chiếu.** A2 near-bound hòa 23 input và thua một input so với A1. Cache có byte parity và lợi ích ở bước mã hóa, nhưng tổ hợp có WA cao hơn A1 trong B2. Trung vị wall cả lượt hầu như không đổi ở khoảng 117,74–117,76 giây. 119/120 lượt B2 đạt verdict hợp lệ. Một timeout của đối chứng v0.6 nhận WA phạt 9 m².

Replay một P-core trên hai ca, seed khác, cho 29 bộ và WA 4,066140 m² ở cả hai arm. Trung vị wall chênh khoảng 0,06 giây. Trung vị thời gian đạt nghiệm tốt nhất của near-bound chậm hơn A1 2,47 giây trong replay. Chưa có bằng chứng về cải thiện tốc độ toàn hành trình. [Đối chiếu B2 và B4](INTEGRATION_ABLATION.md)

Trong bốn ca warm anytime trên E-core, persistent đạt **104 bộ, 10,575330 m² WA** so với cold native **96 bộ, 12,268618 m²**, thắng/hòa/thua **2/1/1**. Selective và destroy đều đạt 103 bộ. Full movable một slice có một lỗi dọn verifier con và tổng WA xấu hơn cold. Preprocessing cache giảm phần đọc/parse, với tổng native batch chỉ khác khoảng 0,8%. Cơ chế có ích tùy nhóm cần được đo tiếp trên nhiều seed và input. [Warm anytime](WARM_START_RESULTS.md) · [Search persistence](PERSISTENT_SEARCH_RESULTS.md)

## Kiến trúc và giới hạn

Narrowphase exact là hotspot Python quan sát được trên sáu layout polygon-only, chiếm **74–82%** thời gian reference verifier. Sau khi thêm C++ filter, fit và wall thành stage lớn nhất trong replay hybrid. Instance serialization cache có byte parity và lợi ích nhỏ về thời gian tuyệt đối. Windows đã chạy được DLL C ABI và một executable PackingSolver library riêng qua các fixture và Job Object. Trạng thái nghiệm hợp lệ vẫn do exact-byte verifier xác nhận trước deadline. [Profiling](EXECUTION_ARCHITECTURE_AUDIT.md) · [Ma trận migration](NATIVE_MIGRATION_MATRIX.md) · [Build](BUILD_PROVENANCE.json)

Bảng A2 giữ **308 lượt official development**, với 306 lượt hợp lệ, một timeout và một lỗi tiến trình của warm-full. Registry BKS riêng đã cập nhật tier 120 giây từ 21 lên 33 trong 44 ca đã khóa, có 15 ca mới có nghiệm ở tier này hoặc tăng số bộ. Độ phủ tier đến 120 giây là 44/44. Bản cục bộ ràng buộc witness bằng digest của input, candidate và token verifier. [Tổng hợp và chỉ mục](EXPERIMENT_LEDGER/README.md)

Kết quả A2 thuộc mô hình R0.7 cục bộ. Checker, giới hạn máy và quyền dùng backend trong môi trường thi còn cần xác nhận. [Các vấn đề cần Astra phản biện](ASTRA_OPEN_QUESTIONS.md) · [Thiết kế A3–A5](A3_A5_UPDATED_DESIGN.md)

[Bảng từng input](EXPERIMENT_LEDGER/results.csv) · [SHA-256 bằng chứng công bố](SHA256SUMS.txt)
