# Bộ điều phối anytime A4

`v063_hybrid` bắt đầu bằng Cardinal-Direct với lịch đích, backfill và seed theo thứ tự action của đối chứng A1. Policy `static` tiếp tục Cardinal-Direct. Policy `warm` chuyển sang movable warm sau nghiệm dương đầu tiên. `stagnation-warm`, `repair` và `hybrid` chỉ đổi operator khi quota đang thử bằng incumbent cộng một và đạt cả ngưỡng thời gian lẫn số lần thử không tăng quota. Một lần tăng quota xóa bộ đếm của trạng thái trước. Hai cấu hình screen `warm-early` và `warm-stagnation` lần lượt dùng một lần thử và 8 giây, hai lần thử và 16 giây.

## Trạng thái và giới hạn thời gian

1. Parent giữ byte nguyên gốc, số bộ, thời gian xác minh và token của incumbent. Một proposal có đúng quota đích, token ràng buộc problem digest và digest của chính byte đó, tiến trình dọn xong, và vẫn còn lease mới được thay incumbent.
2. Cardinal-Direct có hai đường admission. `adapter` giữ verifier subprocess của adapter. `parent` yêu cầu adapter trả proposal, sau đó parent triệu hồi một verifier subprocess riêng. Cả hai cùng dùng native release đã khóa và cùng công thức dự phòng native ban đầu. Kết quả cục bộ của adapter và readback ở parent có thể khác ở sát cutoff, nên mỗi vị trí admission có arm reference riêng.
3. Warm lấy layout đã admit và dùng C++ mutable seed. Worker chỉ chiếu ra proposal sau khi Job của native backend đã dọn xong. Parent kiểm định proposal theo cùng cơ chế với Cardinal-Direct. Cache warm giữ mô tả nguồn trong cùng phiên theo identity của layout; separator persistent thuộc các slice cùng một target ở một native action.
4. D4/D5/D6 nhận bản sao nguồn dưới một Job có deadline riêng. Bố cục đã sửa hoặc trim chỉ là trạng thái tìm kiếm. Đích `k+1` chỉ có điểm khi tạo đủ quota, kiểm định và được parent admit. Các trạng thái cặp đồ thị thuộc pool hữu hạn.
5. Scheduler tính mọi chi phí khi chạy anytime trong cùng ngân sách. Benchmark staging, hợp đồng đầu ra, trace, oracle external recheck và penalty do harness R0 giữ. Bộ điều phối mặc định dùng Python reference; hybrid được chọn tường minh trong manifest nghiên cứu.

```mermaid
flowchart LR
    S[Cardinal-Direct] --> P[Proposal]
    B[Incumbent đã kiểm định] --> O[Warm / repair / góc mở rộng]
    O --> P
    P --> V[Verifier độc lập trong Job]
    V -->|Quota và byte khớp, lease còn hạn| B
    B --> X[Xuất đúng byte]
```

Chế độ conditioned chuẩn bị cùng một nguồn được kiểm định cho mọi arm và cấp cùng lease action 16 giây trong ngân sách ngoài 24 giây. Tên tệp nguồn đến từ manifest chẩn đoán. Anytime tự tạo nguồn, dùng đặc trưng trạng thái trong lần chạy và không đọc thư mục bố cục lịch sử. Trong cả hai chế độ, oracle Python kiểm lại output cuối dưới Job riêng của harness.

[Thực nghiệm thành phần](COMPONENT_ABLATION.md) · [Quy trình và bằng chứng](EXPERIMENT_LEDGER/README.md)
