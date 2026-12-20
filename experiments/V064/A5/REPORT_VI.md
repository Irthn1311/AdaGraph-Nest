# ADA-DO-04 · AdaGraph-Nest v0.6.4

## Kết quả

**Parent hybrid-fit là ứng viên A6 chính. Direct reliable (P0) là cấu hình dự phòng.** Trên D3 fresh 120 giây, Parent đạt 1.207 bộ và WA 120,922323 m². P0 kém đúng một bộ, hòa 63/64 block và tăng WA 0,247412 m². P3 đạt 1.203 bộ và WA 122,035885 m². Cả 320 lượt D3 hợp lệ và qua xác nhận deadline, cleanup. [Kết quả D3 đầy đủ](INTEGRATED_120S_RESULTS.md) · [Recipe ứng viên](FINAL_CANDIDATE_REGISTER.md)

D0–D4 có **958/958 lượt terminal hợp lệ**, gồm 40 D0, 330 D1, 240 D2, 320 D3 và 28 D4. Bốn lượt Team ở D0 đầu là valid empty. Hậu kiểm tìm được nghiệm dương từ proposal của cả bốn lượt, còn điểm gốc giữ nguyên. Probe Team-native `fits` 12 lượt trên E19, chín lượt scaling và hai lượt profiling nằm ngoài số đếm chính. [Ledger theo input](EXPERIMENT_LEDGER/results.csv) · [Bằng chứng theo pha](EXPERIMENT_LEDGER/README.md)

### Reliability

- Bản qualified sửa lỗi thiếu pin SHA của DLL khiến kiểm định rơi về reference và thêm dự phòng theo số pose, số đỉnh và thời gian admission đã quan sát. Team đi từ 0 lên 82 bộ qua vòng D0 qualified trên bốn input, trong phép đo tác động kết hợp. [Hồi quy D0](DEADLINE_CLEANUP_REGRESSION.md)
- Fault injection xác nhận Job bị cắt sau khi flush token vẫn loại proposal hết lease và giữ exact byte của incumbent cũ khi cleanup đã xác nhận. Khi chưa xác nhận cây tiến trình đã dọn, cơ chế giữ nguyên fail-closed. [Thiết kế và test](RELIABILITY_OPTIMIZATION.md)
- Replay seed gốc trên `set_000495.json` và `set_000700.json` có sáu lượt sạch, cùng đạt lần lượt 12 và 28 bộ. Hai lỗi lịch sử không tái hiện trên một P-core, kể cả với đối chứng cũ. Điểm gốc của C3 giữ nguyên. [Controlled replay](CONTROLLED_REPLAY.md)

### Native và chuyển bố cục

- Kernel v4 của Khoa giảm 1,540713 m² WA so với Team-native cũ trên D2. D3 Team improved đạt 1.157 bộ và WA 140,345405 m². Block thắng Parent duy nhất là `set_000095.json`, seed 406433. Replay đúng seed trên một P-core hòa 20 bộ. Bằng chứng chưa đủ để xác định nhóm hình học Team vượt ổn định. [Team-native và timing](TEAM_NATIVE_EXPANSION.md)
- Scaling Team-native trên ba input đạt 94, 92 và 95 bộ ở 1, 2 và 4 luồng. Dùng bốn luồng tốn 3,94 lần CPU time của một luồng trong probe này. [Scaling ledger](EXPERIMENT_LEDGER/team-scaling.csv)
- NestCore của Phát có 24/24 lượt hợp lệ và đạt 473 bộ trên D2. Đây là backend C++ độc lập giữ được bố cục dương và có adapter R0.7. Không được chọn vào nhóm D3 sau screen. [Ablation D2](COMPONENT_ABLATION.md)
- Team warm nạp source ở 30/30 block và đạt `k+1` ở 10/30. Team cold đạt 6/30. Direct đạt đúng cùng 10 block với warm. Exact-pose retention của Team warm có median 0% trong 10 kết quả tăng quota, phù hợp với seed movable được tái bố trí. [Chuyển trạng thái](CROSS_SOLVER_STATE_TRANSFER.md)

### Stagnation và policy

- Engine D4 dựng strict seed ở 30/30, thiếu quota trong pool ở 20/30 và không tìm được gain. Quota frontier đạt 2/30, cả hai block direct cũng giải được. `fits` thua `legacy` ở hai block và hòa bốn block trong probe E19. [Geometry](GEOMETRY_OPERATOR_RESULTS.md) · [Can thiệp plateau](STAGNATION_ESCAPE_RESULTS.md)
- D3 P3 thua P0 ở ba block, hòa 61. P3 gọi 87 action Team và bốn action mở góc, cả hai loại không làm tăng quota. Team chiếm gần 47 giây trung bình mỗi invocation P3. P5 có điểm D2 thấp hơn static trên cùng thiết kế. P6 giữ fallback tĩnh do coverage theo operator và horizon chưa đủ cho A5. [Policy](DECISION_POLICY_EVALUATION.md) · [Learning eligibility](LEARNING_ELIGIBILITY.md)
- Certified gap trung vị là bốn bộ ở cả năm arm D3. Không arm nào có lượt chạm cận. BKS prior gap trung vị là 0 ở Parent và P0. Overlay ghi bốn witness mới hoặc tăng quota ở tier fresh 120 giây và năm ở tier terminal tối đa 120 giây. BKS dùng cho phân tích. [Landscape và BKS](PERFORMANCE_LANDSCAPE_UPDATE.md)

### Kiểm thử, tái lập và A6

Regression Windows tại `ff3b158` báo **822 đạt, 58 skip**. Bốn test retention bổ sung đạt riêng và đọc lại đủ 330 lượt D1. Bản native profiling qua 10 test Team, gồm hai fixture chạy executable thật. CI kiểm Windows reference và Linux prototype smoke.

A6 còn phải khóa điều kiện BTC, gồm checker, timing, tài nguyên và quyền dùng backend, trước khi mở holdout đã khóa. A5 dùng oracle R0.7 local và không dùng holdout để tuning. [Kế hoạch A6](A6_QUALIFICATION_PLAN.md) · [Provenance](BUILD_PROVENANCE.json) · [Câu hỏi Astra](ASTRA_OPEN_QUESTIONS.md)
