# A5.1 · Hồi quy deadline và cleanup

## Hai lượt C3 đã đóng

| Input và lượt | Trace và receipt cục bộ | Điểm lịch sử |
| --- | --- | --- |
| `set_000495.json`, parent hybrid-fit, run 92, seed 306333, 120 giây | Action 4 nhắm 12 bộ. Job native thoát sạch. Verifier có token `VALID` khớp candidate 12 bộ nhưng ở trạng thái `timed_out` sau 2,674112 giây và chưa xác nhận dọn sạch trong lease. Stdout khớp đúng byte của incumbent 10 bộ từ action 3. Solver trả mã 2. Job ngoài xác nhận cleanup và kết thúc trong hạn sau 11,820407 giây. | `nonzero_exit`, **0 bộ, WA 9 m²**. |
| `set_000700.json`, Cardinal-Direct A1, run 206, seed 306333, 120 giây | Action 15 log commit 20 bộ tại khoảng 105,481 giây từ lúc Job ngoài bắt đầu. Trace dừng ở dispatch action 17 nhắm 21 bộ, lúc khoảng 113,164 giây. Stdout có 0 byte. Job ngoài đã yêu cầu terminate, chưa xác nhận dọn sạch khi chốt và kết thúc ở 120,000921 giây, muộn khoảng 0,921 ms. | `timeout`, **0 bộ, WA 9 m²**. |

Với run 92, hậu kiểm Python reference trên chính candidate của action 4 khớp toàn bộ token hybrid đã lưu, gồm hai digest, verdict, quota 12 và WA. Đối chiếu byte ở run gốc cũng xác nhận candidate 12 bộ khác stdout 10 bộ. Hậu kiểm có giá trị chẩn đoán hình học. Lượt gốc chịu penalty do lỗi admission terminal. [Receipt đã lược dữ liệu riêng của run 92](../../V063/A3-A4/EXPERIMENT_LEDGER/c3-run92-diagnostic.json)

Với run 206, trace chứng minh có commit bên trong lượt, còn Job ngoài và stdout quyết định điểm terminal. Harness dừng cấp việc sau lỗi cleanup. Audit sau đó ghi nhận không còn process khớp, giữ 194 lượt terminal và tiếp tục 62 lượt còn lại từ cùng manifest và SQLite. Điểm của run 206 giữ theo lượt gốc. [Audit run 206](../../V063/A3-A4/EXPERIMENT_LEDGER/c3-run206-diagnostic.json) · [Bảng điểm C3](../../V063/A3-A4/EXPERIMENT_LEDGER/results.csv)

## Hồi quy tổng hợp đã thực hiện

Biên nhận lane tại `a7e43f5` ghi **20 test reliability đạt**. Đã đọc lại các receipt cục bộ của lượt test cuối trong `results/v064-reliability-final-*` ở worktree lane. Ba test dùng Windows Job Object thật trên E19 (`0x80000`). Các nhánh thời điểm và cleanup giả lập dùng đồng hồ hoặc runner do test điều khiển. [Nguồn test tại checkpoint A5](../../../tests/r07/test_v064_reliability.py)

| Tình huống | Bằng chứng kiểm thử |
| --- | --- |
| Verifier cô lập, DLL đã pin | Receipt ghi `effective_variant=hybrid-fit`, Job thoát mã 0 và được dọn sạch. Token `VALID` cho 2 bộ khớp byte candidate và kết quả Python reference của fixture. Test kiểm commit lại chính byte đó. |
| Tương tự 495, verifier flush token rồi treo | Worker tổng hợp flush token `VALID` 2 bộ khớp candidate, sau đó ngủ qua cutoff. Job thật báo `timed_out`, `termination_requested=true` và `cleanup_confirmed=true`. Parent trả `admission_timeout`, bỏ proposal và giữ incumbent 1 bộ. |
| Cleanup vẫn bất định hoặc verifier đã thoát đúng hạn nhưng còn dọn Job | Runner giả lập kiểm hai nhánh riêng. Cleanup chưa xác nhận làm planner từ chối cấp lease tiếp theo. Root thoát thành công trong hạn cho phép đọc token sau token cutoff nếu Job được dọn và parent còn kịp commit. |
| Tương tự 700, gần sát mốc xuất kết quả | Coordinator tổng hợp xác minh incumbent 1 bộ, từ chối action mới khi thiếu thời gian và flush 165 byte trùng khớp incumbent. Test Job ngoài kiểm thoát mã 0, trong lease và xác nhận dọn sạch. |
| Staging hoặc readback chậm, token sai | Test kiểm staging vượt cutoff không spawn verifier, readback đến đúng action deadline không commit, và token sai phiên bản, model, digest, verdict, quota hoặc WA bị từ chối. |

Ở test flush rồi treo, receipt đồng thời có `deadline_met=true` và `status=timed_out`. Trường đầu mô tả Job đã dọn trước hạn cleanup. Status mô tả verifier root hết hạn thực thi và làm token mất điều kiện admission. Phải đọc cả hai trường để phân biệt phục hồi incumbent với một proposal mới được chấp nhận. [Runner Windows](../../../src/adagraph_nest/r07/runner.py) · [Điều kiện admission](../../../src/adagraph_nest/r07/v064_reliability.py)

Lệnh chạy lại bộ test tổng hợp trên Windows là `python -m pytest -q tests/r07/test_v064_reliability.py`. Khi chưa cấp DLL và pin cho smoke test, receipt của worker sẽ báo `effective_variant=reference`. Biên nhận lane dùng `effective_variant=hybrid-fit` cho test worker cô lập đã nêu ở trên.

## Nối sang D0 và D4

Kết quả đo D0/D4 do controller chốt riêng. Các test tổng hợp ở trên xác nhận đường xử lý trên fixture và fault injection. Phép so D0 cần ghi trạng thái Job con, Job ngoài, exact stdout và điểm harness sau mỗi case. D4 cần ghi các trường này cùng seed, thời gian thực và cấu hình một P-core cho các ca `set_000495.json` và `set_000700.json`. Nếu seed khác 306333, ghi là lượt so mới trên cùng input. Đích đối chiếu khi công bố là `CONTROLLED_REPLAY.md` và các dòng D0/D4 trong `EXPERIMENT_LEDGER/results.csv`. [Manifest và seed mặc định của A5](../../../scripts/r07/v064_campaign.py)
