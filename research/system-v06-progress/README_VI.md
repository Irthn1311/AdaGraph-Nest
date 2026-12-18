# AdaGraph-Nest v0.6 · Tiến độ và bằng chứng phân tích

Tôi đang phát triển AdaGraph-Nest cho bài toán xếp tối đa số bộ chi tiết hoàn chỉnh lên tấm vật liệu cố định. Mục tiêu là đầu ra hợp lệ, tổng WA thấp và thời gian chạy nằm trong 120 giây. Sáu nguyên tắc nghiên cứu trước đây vẫn áp dụng. Nguyên tắc thứ bảy lấy kết quả theo đề thi làm tiêu chí ưu tiên khi chọn kiến trúc, engine và chính sách.

## Trạng thái bàn giao

Benchmark và các bộ điều phối đã dừng theo yêu cầu lúc 15:08 ICT ngày 18/12/2026. Checkpoint gốc và các lượt đã ghi được giữ lại.
Cohort chính thức đã lưu 160/4.000 lượt 120 giây và 1.054/6.000 lượt sàng lọc 15 giây.

| Profile | Lượt kết thúc | Hợp lệ | Worker cao nhất ghi nhận | Lượt/giờ ở lần ghi cuối |
|---|---:|---:|---:|---:|
| p6 | 80/80 | 80 | 6 | 1028 |
| all20 | 77/80 | 77 | 17 | 2139 |

Dòng `all20` dùng cấu hình yêu cầu 20 slot. Nếu chưa đủ lượt, tốc độ là số đọc đến lúc dừng và chưa dùng để chọn profile.
Các claim chưa hoàn tất giữ nguyên trong SQLite để đối chiếu nếu chiến dịch được tiếp tục trong tương lai.

## Checkpoint và hướng nghiên cứu

- Repository `Irthn1311/AdaGraph-Nest`. Thiết kế R0.7. Public v0.5 đọc lại đúng `b8222ff`. Implementation v0.5 là `ba630ae`. Mã giải đã khóa của đợt v0.6 hiện tại là `b1db02b`. Công cụ điều phối và phân tích tích hợp hiện tại là `1a4f39e`.
- V0.4 tập trung D6, đồ thị, E0–E4, phối hợp đa engine, deadline và holdout. V0.5 bổ sung đối chứng quốc tế, BKS, cận toán học, chẩn đoán nút thắt và tìm kiếm giữ cơ hội. V0.6 tập trung hạ tầng đo, PackingSolver, Dual-Core, cận, policy và thực nghiệm toàn bộ training.
- Laptop i7-12700H, Windows 11, 16 GB RAM, RTX 3050 Ti 4 GB. Windows đọc được sáu P-core có SMT và tám E-core, tổng 20 luồng logic. Các phép so hiện lưu dùng sáu luồng trên sáu P-core, một luồng cho mỗi cây tiến trình.
- Quy trình đã điều chỉnh theo hướng **chứng minh ứng viên có tính cạnh tranh trên mẫu phân tầng đủ đa dạng trước khi chi thêm ngân sách 120 giây trên cả 1.000 input**. Các lượt đã đo và phạm vi 1.000 input cho bước kiểm chứng cuối vẫn được giữ.

## Các task đã giao và trạng thái

| Hướng | Đã làm và bằng chứng thực tế | Phần còn mở |
|---|---|---|
| R0 · Hạ tầng benchmark | Windows Job Object, affinity, SQLite, ledger ghi theo lượt, resume từ checkpoint, kiểm định ngoài độc lập và ghi đủ WA phạt. Hiệu chuẩn 12 giây đạt 64/64 hợp lệ. Ở 1/2/4/6 worker lần lượt đo 338/681/1.309/1.324 lượt mỗi giờ. Replay controlled 120 giây đạt 12/12 hợp lệ và 11/12 cặp cùng số bộ với chế độ sáu worker. | Pilot phần cứng mới đo 6 P, 12 luồng P-SMT, 14 lõi vật lý P+E và đủ 20 luồng. Giữ nguyên hard cap và cùng mask trong từng block đối chứng. Số liệu đã ghi trước lúc dừng nằm ở đầu tài liệu. |
| S12 · PackingSolver | Giữ Quota Ladder v0.5. Đã triển khai lịch target linear, adaptive, exponential và bound-guided, kernel cardinal và full-angle, ghi receipt và lưu nghiệm xác minh. `bound + orthogonal` dẫn đầu vòng development đã đo. | Đo trên mẫu chính thức rộng hơn, kiểm tra ổn định qua nhóm hình học, seed và holdout độc lập. |
| S13 · Dual-Core | D6 và Packing chia sẻ số bộ đã xác minh, cận và target. D6 nhập lại bố cục đã xác minh của cùng engine. Các nhánh thử nghiệm thêm menu theo stagnation, dự phòng dọn Job và đưa đề xuất Packing nguyên byte tới verifier độc lập của coordinator. Đã có test chức năng kiểm tra quota, deadline, byte và fallback. | Đo ablation cùng ngân sách để biết các cơ chế mới giúp Dual đến mức nào. Chuyển giao khóa cứng chỉ đã qua fixture native và có rào cản số học trên bố cục thật. |
| S14 · Mathematical Intelligence | Census 1.000/1.000 input hoàn tất. Đã tái tính 12 chứng nhận chiếu đĩa. Cận mạnh nhất trên 1.000 ca giữ nguyên so với v0.5, tổng cận trên 22.148 bộ trong mô hình R0.7. | Đối chiếu scorecard cuối với cận và BKS, ghi số ca đạt cận có chứng minh. Kết quả phủ định trên pool hữu hạn giữ phạm vi pool. |
| S15 · Adaptive Intelligence | Thu E2 trên 37/37 lượt hợp lệ. Train 35 lượt và 416 hành động, gồm 65 hành động chưa quan sát hết horizon. Calibration 20 hành động từ hai job, có 0 menu đủ dữ liệu hỗ trợ. Ablation hoàn tất 96/96 hợp lệ và E3/E4 dùng fallback tĩnh ở toàn bộ 634 quyết định. | Pipeline fit từ full screen và diagnostic theo nhóm hình học đã có mã. Cần đạt độ phủ menu nhiều engine trước khi kiểm tra lợi ích learned policy. Dữ liệu holdout nằm ngoài fitting. |
| S16 · Thực nghiệm và phát hành | Kiểm tra manifest 1.000 input với SHA-256. Bốn arm khác nhau ở 120 giây và sáu arm ở 15 giây. Role Packing mới và v0.6 tích hợp dùng cùng recipe nên chạy một lần. Chuẩn bị ba job holdout mới từ Fance, FreeSewing Huey và JPL Open Source Rover. Hạ tầng registry, BKS, Performance Landscape, report và SHA-256 đã có. | Chạy vòng qualification trước. Sau đó khóa ứng viên, hoàn thành scorecard toàn bộ, seed bổ sung, holdout, BKS, báo cáo và GitHub readback. Phát hành v0.6 chưa diễn ra. |

## Dữ liệu cạnh tranh đã đo

Các hàng dưới là kết quả development. Tổng WA đã tính phạt cho lượt lỗi theo quy tắc harness.

| Pha | Packing v0.6 `bound + orthogonal` | Quota Ladder v0.5 | Dual mạnh nhất trong pha |
|---|---:|---:|---:|
| Sàng lọc 30 giây, 12 ca | 152 bộ · 39,465517 m² | 104 bộ · 56,238566 m² | `dual-switch` 103 bộ · 58,892453 m² |
| Finalist 120 giây, 8 ca | 138 bộ · 18,417566 m² | 134 bộ · 19,572878 m² | `dual-switch-online` 82 bộ · 35,948603 m² |

- Packing mới thắng 9 và hòa 3 khi ghép theo input ở 30 giây. Ở vòng 120 giây, Packing mới giảm khoảng 5,9% WA so với ladder v0.5. Đây là tín hiệu đủ để ưu tiên ứng viên Packing standalone trong vòng tiếp theo.
- Dual `switch-online` dùng fallback tĩnh trong toàn bộ 261 quyết định của vòng finalist. Chênh lệch WA của các arm learned hiện chưa chứng minh lợi ích học. Dual còn các lỗi dọn worker nội bộ. Benchmark vẫn giữ mỗi lỗi và tính đầy đủ WA phạt, kể cả khi bộ giám sát ngoài xác nhận đã dọn cây tiến trình.
- Profiling ghi 364 lượt gọi native từ Dual, trung vị 0,805 giây. Tổng hai lượt kiểm định có trung vị 4,546 giây trên 120 hành động có cả hai. Có 124/244 lần verifier bên worker timeout với cleanup xác nhận. Biến thể parent-admission giữ nguyên verifier độc lập cuối và chỉ gửi đề xuất tới đó một lần. Đã qua test chức năng. Hiệu quả end-to-end đang chờ benchmark.
- Thử chuyển giao khóa cứng giữ đúng hai pose trong fixture native và verifier ngoài xác nhận `VALID n=2`. Trên 46 bố cục D6 thực tế, codec lossless hiện tại loại cả 11.625 vị trí do biểu diễn binary64 của đỉnh gốc. Phép đo residual cho thấy 9.687 polygon gần góc bội 90° trong 45/46 bố cục. Đây là hướng để nghiên cứu cách mã hóa, còn thiếu kiểm chứng định lượng khoảng hở và lợi ích tìm kiếm.
- Kiểm thử tích hợp Windows đã ghi 519 đạt, 4 bỏ qua tại checkpoint được kiểm thử, kèm test native riêng. Demo của ban tổ chức đồng thuận 13/16 fixture tổng hợp. Ba chênh lệch liên quan làm tròn hoặc dựng lại hình học. Bộ chấm chính thức, giới hạn tài nguyên và quyền dùng backend trong bài nộp vẫn chưa được xác minh. [Demo IT Hackathon](https://it-hackathon-2026.vercel.app/)

## Tiến độ benchmark

Ảnh chụp UTC `2026-12-18T07:58:39.006143+00:00` từ SQLite checkpoint.

| Pha chính thức | Lượt xong | Hợp lệ | Input đủ arm của pha |
|---|---:|---:|---:|
| Baseline 120 giây | 96/2000 | 94 | 48/1.000 |
| Challenger 120 giây | 64/2000 | 62 | 30/1.000 |
| Baseline 15 giây | 530/2000 | 530 | 263/1.000 |
| Challenger/Graph/E2 15 giây | 461/4000 | 461 | 114/1.000 |

Các phép đo khép vòng trên development nằm trong aggregate. Bảng tiến độ giữ riêng phạm vi chứng cứ của các lượt hữu hạn.

## Khi tiếp tục chiến dịch

1. Đọc kết quả pilot phần cứng theo tốc độ, số slot thực, WA, lỗi, RAM và lớp P/E/SMT. Dùng profile rộng hơn nếu phép đo xác nhận lợi ích và vẫn ghép đối chứng cùng tài nguyên. Phương án tăng tốc đang chuẩn bị là một cohort phần còn lại có phân lớp CPU. Các kết quả đã đo giữ trong checkpoint gốc.
2. Chạy qualification 30 giây trên khoảng 100 ca chính thức phân tầng. Đưa Packing v0.5, D6 v0.5, Packing `bound` và các biến thể triển vọng vào cùng block. Sau đó chạy 120 giây trên khoảng 40 ca khác để kiểm tra các finalist. Phần tạo manifest qualification đang triển khai. Các tập này thuộc development.
3. Chọn ứng viên dựa trên số bộ, WA, độ hợp lệ, deadline và độ ổn định theo nhóm hình học. Packing standalone hiện là ứng viên hàng đầu quan sát được. Dual cần chứng minh phần phối hợp thực sự mang lại lợi ích. So sánh policy học dựa vào độ phủ menu và lợi ích thực đo.
4. Khi đã khóa ứng viên mạnh, hoàn thành benchmark đủ 1.000 official input, các seed kiểm tra thêm và holdout độc lập. Giữ scorecard theo profile tài nguyên, biên bản verifier và SHA-256. BKS phục vụ nghiên cứu, tách khỏi chương trình dự thi. Chỉ công bố mã nguồn và bằng chứng phù hợp, sau đó đọc lại commit, tree và byte báo cáo từ GitHub.

## Bằng chứng và mã nguồn

- [aggregate.json](aggregate.json) chứa số tổng hợp theo pha và các digest để đối chiếu.
- [capacity-runner.patch](capacity-runner.patch) chứa tùy chọn phần cứng thử nghiệm.
- [action-study.patch](action-study.patch) chứa biến thể Dual, policy và bộ fit thử nghiệm.
- [packing-locks.patch](packing-locks.patch) chứa codec khóa chọn lọc và fixture.
- [SHA256SUMS.txt](SHA256SUMS.txt) ghi SHA-256 của từng tệp.

Đây là checkpoint để phân tích. Điểm 1.000 ca và khuyến nghị dự thi chờ các phép đo đã khóa.
