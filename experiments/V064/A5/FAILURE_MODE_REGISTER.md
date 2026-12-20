# ADA-DO-04 · Sổ sự cố reliability A5

Sổ phân biệt sự cố đã quan sát trên input chính thức, đường xử lý đã qua fault injection và bằng chứng còn chờ từ D0/D4. Điểm lịch sử lấy từ ledger đã đóng. Số bộ trong trace, token hậu kiểm và số bộ được chấm là các số liệu riêng. [Hồi quy và receipt](DEADLINE_CLEANUP_REGRESSION.md) · [Ledger C3](../../V063/A3-A4/EXPERIMENT_LEDGER/results.csv)

## Sự cố có dữ liệu lịch sử

| Sự cố | Chứng cứ và điểm đã đóng | Xử lý A5 và điều kiện ghi nhận |
| --- | --- | --- |
| Verifier có token nhưng Job admission chưa dọn xong | C3 run 92, `set_000495.json`, seed 306333. Incumbent 10 bộ, token hậu kiểm hợp lệ 12 bộ. Lượt `nonzero_exit` được chấm 0 bộ và WA 9 m². [Receipt V063](../../V063/A3-A4/EXPERIMENT_LEDGER/c3-run92-diagnostic.json) | Tách token cutoff khỏi hạn dọn Job. Nếu verifier timeout nhưng dọn sạch trong lease, giữ incumbent cũ. Nếu thiếu xác nhận cleanup, dừng dispatch và fail-closed. Hai nhánh đã có test tổng hợp. Chờ D4 xác nhận trên input gốc. |
| Outer Job hết hạn trước khi có stdout | C3 run 206, `set_000700.json`, seed 306333. Trace có commit 20 bộ. Stdout rỗng, deadline trễ và outer cleanup chưa xác nhận. Lượt `timeout` được chấm 0 bộ và WA 9 m². [Receipt V063](../../V063/A3-A4/EXPERIMENT_LEDGER/c3-run206-diagnostic.json) | Planner chừa phần cuối cho xuất byte incumbent và từ chối lát search thiếu thời gian. Một Job tổng hợp đã kiểm việc xuất incumbent sau khi từ chối dispatch muộn. Chờ D4 đo thời gian thoát và stdout thực trên input gốc. |
| Team-native có layout lớn nhưng hết thời gian kiểm định | C4 `set_000326.json`, seed 306331, team-native với reference admission. Candidate cuối và snapshot bị cutoff, cả hai Job được dọn sạch. Lượt gốc trả empty `VALID`, 0 bộ, WA 9 m². Hậu kiểm candidate cuối và snapshot lần lượt xác nhận 32 và 31 bộ. [Receipt V063](../../V063/A3-A4/EXPERIMENT_LEDGER/team-cutoff-diagnostics.json) · [Kết quả nhánh thành viên](../../V063/A3-A4/TEAM_BRANCH_REVIEW.md) | Đo riêng thời điểm đề nghị, số proposal đã admit trước hạn và chi phí verifier. Kiểm định sớm phải đi qua cùng contract exact bytes. Giá trị của đường proposal sớm trên input chính thức thuộc panel team-native A5. |

## Các nhánh cần phân biệt khi đọc trace A5

| Trạng thái | Dấu hiệu và quyết định |
| --- | --- |
| Miss ở search hoặc lỗi chuyển đổi | Xem receipt native trước. Ghi riêng chưa có certificate, certificate/quota sai và hết thời gian đọc hoặc chuyển đổi. Các trường hợp này có thể kết thúc action với incumbent cũ nếu cleanup đã xác nhận. |
| `proposal_cleanup_failure` hoặc `admission_cleanup_failure` | Trạng thái dọn Job tương ứng chưa xác nhận. Từ chối proposal, dừng cấp action và kết thúc fail-closed. Kill request là tín hiệu riêng với xác nhận cây đã dọn. |
| `admission_timeout` hoặc `admission_cleanup_late` | Đã qua gate xác nhận cleanup, nhưng verifier hết hạn thực thi hoặc runner kết thúc ngoài hạn cleanup của lease. Proposal bị loại. Incumbent cũ vẫn có thể được xuất nếu tất cả cleanup được xác nhận và parent còn kịp hạn cuối. |
| Token lỗi, identity sai hoặc quota không đạt | `admission_token_failure`, `admission_identity_failure` và `admission_rejected` tách lỗi đọc hoặc phiên bản token, binding problem/candidate và verdict/quota/WA. Test đối chiếu cho từng nhánh giữ incumbent cũ. |
| Chuyển đổi, staging hoặc commit sát hạn | `admission_conversion_cutoff`, `admission_launch_cutoff` và `admission_commit_cutoff` xác định bước thiếu thời gian. Chỉ commit trước action deadline. Khi planner từ chối action trước launch, đo riêng thời gian còn lại và kết quả terminal. |
| Worker thoát lỗi, lỗi giới hạn bộ nhớ hoặc Job ngoài quá hạn | Giữ mã thoát, `termination_requested`, `cleanup_confirmed`, `deadline_met` và kích thước stdout ở đúng lớp. Test runner phủ lỗi launch và giới hạn memory Job. Tác động lên penalty của toàn coordinator trên panel thực cần kết quả D0/D4. |

Các mã admission thuộc [mã A5.1](../../../src/adagraph_nest/r07/v064_reliability.py). Các điều kiện Job và lỗi tài nguyên được kiểm riêng trong [test runner](../../../tests/r07/test_runner.py) và [test reliability](../../../tests/r07/test_v064_reliability.py).

## Điều kiện đóng sự cố

Ghi mỗi replay theo input, arm, seed, budget và profile tài nguyên của manifest. Đối chiếu thời điểm gain cuối, cutoff của action, trạng thái Job con và Job ngoài, cuối cùng là verdict reference và điểm terminal của harness. Đếm empty `VALID` riêng với lượt terminal bị phạt dù đều có WA 9 m². Một lượt sạch bổ sung bằng chứng cho đúng cấu hình đã đo. Tần suất lỗi cần mẫu ghép qua các lượt D0/D4 và bảng chính D3 có tính penalty. Kết quả sẽ nối tới `EXPERIMENT_LEDGER/results.csv`, `CONTROLLED_REPLAY.md` và `INTEGRATED_120S_RESULTS.md` khi các pha tương ứng được chốt.

Ở D0 trước qualification, cả bốn lượt Team có proposal nhưng verifier chạy fallback reference do thiếu pin DLL. Chúng giữ trạng thái valid empty, 0 bộ và WA 9 m² mỗi lượt. D0 qualified xuất nghiệm dương ở cả bốn lượt Team. D3 đạt 320/320 valid và nhóm D4 replay lỗi đạt 6/6 valid. Hai lỗi terminal C3 giữ nguyên trong dữ liệu lịch sử. [Kết quả D0 và replay](DEADLINE_CLEANUP_REGRESSION.md)
