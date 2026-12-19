# ADA-DO-03 · AdaGraph-Nest v0.6.3

## Kết quả chính

**Hybrid warm-angle giảm WA 32,21% trước Cardinal-Direct A1** trên C3 fresh 120 giây, 32 input development và hai seed. Cấu hình đạt **1.191 bộ, WA 122,864795 m²**, so với **988 bộ, WA 181,250862 m²** của A1. Kết quả ghép cặp là **29 thắng, 35 hòa** và cả 64 đầu ra của challenger qua oracle độc lập. C3 giữ nguyên hai lượt phạt, mỗi lượt 9 m². [Bảng C3 và từng seed](INTEGRATED_120S_RESULTS.md) · [Điểm từng input](EXPERIMENT_LEDGER/results.csv)

Trên 62 block mà cả bốn arm có kết quả hợp lệ, hybrid warm-angle vẫn giảm WA **30,21%** trước A1. Parent hybrid-fit có WA thấp hơn hybrid warm-angle 0,517854 m² trong phần này. Cardinal-Direct tạo 1.190 trong 1.191 bộ của arm dẫn đầu. Mở góc toàn miền đóng góp một bộ. Trung vị thời gian giữ nguyên nghiệm cuối của arm dẫn đầu là 92,867 giây, so với 54,842 giây của A1. Giảm thời gian tới nghiệm tốt diễn ra cùng với plateau dài hơn ở phần sau. [Kiểm độ nhạy và phân rã action](INTEGRATED_120S_RESULTS.md)

## Điều đã được tách bằng đối chứng

Trong C2 ở 30 giây trên 20 input, thay reference bằng hybrid trong cùng coordinator giảm WA từ 45,028836 xuống 39,782944 m², tăng từ 351 lên 368 bộ. Kết quả lặp lại ở cả hai vị trí admission. Trong phép so riêng cùng parent, thêm fit/wall nguyên đưa kết quả từ 368 lên 369 bộ và giảm WA thêm 0,642197 m². Xác minh nhanh hơn chủ yếu tạo thêm cơ hội để nhận nghiệm từ search hiện có. [Ablation](COMPONENT_ABLATION.md) · [Bằng chứng verifier](NATIVE_VERIFIER_INTEGRATION.md)

Sổ C0–C2 đã đối chiếu 1.018 lượt, gồm 208 lượt C1 bổ sung dùng cùng nguồn archive và hai E-core. Tất cả 208 lượt thực thi action. Direct, cold và các biến thể warm đều thêm một bộ ở hai seed của `set_000755.json`. D4, D5, D6 và mở góc đạt 0/16 mỗi arm trong panel này. [Ablation cùng nguồn](COMPONENT_ABLATION.md) · [Cấu hình đã khóa](EXPERIMENT_LEDGER/benchmark-recipes.json)

Trong C4 trên một P-core, cả ba challenger đạt 37 bộ trên `set_000130.json`, so với 20 của A1. Trên `set_000019.json`, các arm đều đạt 20 bộ. Parent hybrid-fit đạt mức đó ở giây 12,479, so với giây 102,774 của A1. So với parent hybrid, trung vị verifier giảm từ 2,036 xuống 1,172 giây và fit/wall giảm từ 1,165 xuống 0,293 giây. Cả 8 lượt qua oracle. [Controlled replay](CONTROLLED_REPLAY.md)

Trên sáu ca fresh 300 giây C5, hybrid warm-angle đạt 162 bộ và WA 10,872290 m². A1 đạt 114 bộ và WA 21,599367 m². Challenger có thêm gain sau giây 120 ở hai ca, A1 ở bốn ca. C5 dùng lượt mới và seed riêng để đo headroom. Sổ C0–C5 đóng 1.296 lượt, trong đó 1.294 lượt qua oracle. [Chi tiết C5](PERFORMANCE_LANDSCAPE_UPDATE.md) · [Bảng toàn bộ](EXPERIMENT_LEDGER/results.csv)

## Những gì đã đủ bằng chứng

- **Native admission.** Exact-byte commit đã nối vào Job được giới hạn và giữ oracle cuối độc lập. Hậu kiểm tìm được 9 candidate khác nhau đủ quota trong các ca verifier cutoff của C2. Điểm lịch sử giữ theo deadline đã khóa. [Tích hợp](NATIVE_VERIFIER_INTEGRATION.md)
- **Fit/wall.** Mười layout cùng byte có full-result parity. So với hybrid, fit/wall giảm từ 0,703 xuống 0,185 giây trung vị trong replay E-core. 80 biến thể layout từ archive khớp các verdict và trường kết quả với oracle. [Chứng cứ fit/wall](FIT_WALL_ACCELERATION.md)
- **State reconciliation.** Cả ba snapshot A2 round-trip qua oracle ở quota gốc. Cả 12 lượt D4/D5 đi qua import, rồi vướng thời gian graph hoặc quota pool. [Replay](GEOMETRY_STATE_RECONCILIATION.md) · [LNS](LNS_AND_BLOCKER_REPAIR.md)
- **Warm và hybrid.** Runner giữ một incumbent xác minh, cấp lease riêng và ghi đầy đủ hành động. C1 so trực tiếp cold, warm, persistence và repair theo cùng source. C2 component đo thêm thời gian chuyển operator, độ trễ xác minh và điểm cuối. [Thiết kế](HYBRID_COORDINATOR_DESIGN.md) · [Warm](WARM_SEARCH_EXPANSION.md)
- **Nhánh của thành viên.** Kernel C++ của `feat/linux-sota-a2` đã vào arm `team-native`. Sau khi thấy reference verifier hết lease, bổ sung hybrid-fit dưới dạng tùy chọn. Lượt fresh ghép cặp trên `set_000326.json` đạt 31 bộ với hybrid-fit, 0 bộ với team reference và 15 bộ với A1. Oracle kiểm lại cả ba đầu ra. Hai nhánh tài liệu đã có trong lịch sử `main`. [Đối chiếu nhánh](TEAM_BRANCH_REVIEW.md) · [Replay](CONTROLLED_REPLAY.md)

## Trạng thái cấu hình

| Mức bằng chứng | Kết quả |
|---|---|
| Implemented | Parent admission hybrid, fit/wall nguyên, wire-to-seed, warm persistence, blocker và mở góc, cùng arm `team-native`. |
| Correctness-qualified | Oracle Python giữ nguyên. Replay trên 10 layout và 80 biến thể đạt full-result parity. Các lượt có điểm hợp lệ trong bảng đều qua external recheck. |
| Exploratory | Repair và warm cùng nguồn, replay nhánh thành viên và horizon 300 giây trên ca chẩn đoán. |
| Development-validated | C3 fresh 120 giây trên 32 input và hai seed, bổ sung C4 một P-core trên hai ca. |
| Production candidate cho A6 | `v063_hybrid` với `--engine packing-v063 --verifier hybrid-fit --admission parent --policy hybrid --repair-operator none`. Giữ parent hybrid-fit làm đối chứng đơn giản và A1 làm baseline đóng băng. |
| Chưa kiểm chứng | Holdout độc lập, full1000, checker và tài nguyên chính thức, quyền dùng backend theo thể lệ. |

Ưu tiên A5–A6 là giảm mất nghiệm ở admission và cleanup, sau đó kiểm trên holdout đã khóa. Warm và blocker cần cho thấy lợi ích độc lập trên các ca có cơ hội thực sự. Tập 120 giây vẫn có gap chứng nhận trung vị 4 bộ và chưa có lượt chạm cận. [Thiết kế A5–A6](A5_A6_UPDATED_PLAN.md) · [Câu hỏi phản biện](ASTRA_OPEN_QUESTIONS.md)

Tổng ledger phát hành gồm 1.299 lượt, trong đó **1.297 lượt hợp lệ**, tính cả ba lượt fresh bổ sung của nhánh thành viên. [Ledger](EXPERIMENT_LEDGER/results.csv) · [SHA-256](SHA256SUMS.txt)

[Cohort](CASE_REGISTRY.json) · [Nút thắt A1/A2](BOTTLENECK_UPDATE.md) · [Kiểm thử](TEST_REPORT.md) · [Quy trình tái lập](EXPERIMENT_LEDGER/README.md)
