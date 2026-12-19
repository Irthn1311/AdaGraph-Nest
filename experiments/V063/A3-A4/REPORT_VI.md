# ADA-DO-03 · AdaGraph-Nest v0.6.3

## Kết quả ở checkpoint đang đo

Trong phép so ghép cặp C2 ở 30 giây, Cardinal-Direct dùng hybrid verifier đạt **368 bộ, WA 39,782944 m²** trên 20 input. A1 đạt **351 bộ, WA 45,028836 m²**. Hybrid thắng 9 input và hòa 11 ở cả đường adapter lẫn parent. Cả 100 lượt có external recheck hợp lệ. Kết quả đo fresh 120 giây cần được ghi từ C3 trước khi quyết định cấu hình cuối. [Ablation](COMPONENT_ABLATION.md) · [Điểm từng input](EXPERIMENT_LEDGER/results.csv)

Ở phép so thành phần C2, parent hybrid-fit đạt **369 bộ, WA 39,140747 m²**, giảm 13,08% so với frozen A1. Hai cấu hình phối hợp dùng cùng verifier hòa theo WA, với mọi gain đến từ Cardinal-Direct. C2 có 240/240 lượt hợp lệ. C3 khóa 32 ca, hai seed và bốn arm để đo chất lượng ở horizon 120 giây. [Thiết kế C3](PERFORMANCE_LANDSCAPE_UPDATE.md) · [Kết quả thành phần](COMPONENT_ABLATION.md)

Sổ C0–C2 đã đối chiếu 1.018 lượt, gồm 208 lượt C1 bổ sung dùng cùng nguồn archive và hai E-core. Tất cả 208 lượt đều thực thi action. Direct, cold và các biến thể warm đều đạt thêm một bộ ở hai seed của `set_000755.json`. D4, D5, D6 và mở góc đạt 0/16 mỗi arm trong panel này. [Ablation cùng nguồn](COMPONENT_ABLATION.md) · [Cấu hình đã khóa](EXPERIMENT_LEDGER/benchmark-recipes.json)

## Những gì đã đủ bằng chứng

- **Native admission.** Exact-byte commit đã nối vào Job được giới hạn và giữ oracle cuối độc lập. Hậu kiểm tìm được 9 candidate khác nhau đủ quota trong các ca verifier cutoff của C2. Điểm lịch sử giữ theo deadline đã khóa. [Tích hợp](NATIVE_VERIFIER_INTEGRATION.md)
- **Fit/wall.** Mười layout cùng byte có full-result parity. So với hybrid, fit/wall giảm từ 0,703 xuống 0,185 giây trung vị trong replay E-core. 80 biến thể layout từ archive khớp các verdict và trường kết quả với oracle. [Chứng cứ fit/wall](FIT_WALL_ACCELERATION.md)
- **State reconciliation.** Cả ba snapshot A2 round-trip qua oracle ở quota gốc. Cả 12 lượt D4/D5 đi qua import, rồi vướng thời gian graph hoặc quota pool. [Replay](GEOMETRY_STATE_RECONCILIATION.md) · [LNS](LNS_AND_BLOCKER_REPAIR.md)
- **Warm và hybrid.** Runner giữ một incumbent xác minh, cấp lease riêng và ghi đầy đủ hành động. C1 so trực tiếp cold, warm, persistence và repair theo cùng source. C2 component đo thêm thời gian chuyển operator, độ trễ xác minh và điểm cuối. [Thiết kế](HYBRID_COORDINATOR_DESIGN.md) · [Warm](WARM_SEARCH_EXPANSION.md)
- **Nhánh của thành viên.** Kernel từ `feat/linux-sota-a2` đã vào arm `team-native` qua Windows Job và verifier hiện có. Hai nhánh tài liệu đã có trong lịch sử `main`. [Đối chiếu nhánh](TEAM_BRANCH_REVIEW.md)

[Cohort](CASE_REGISTRY.json) · [Nút thắt A1/A2](BOTTLENECK_UPDATE.md) · [Kiểm thử](TEST_REPORT.md) · [Quy trình tái lập](EXPERIMENT_LEDGER/README.md)
