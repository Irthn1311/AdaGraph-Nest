# A5.1 · Điều phối deadline và bảo toàn incumbent

Thiết kế tại `55e0760` dành thời gian riêng cho native search, dọn tiến trình, chuyển đổi candidate, kiểm định, commit và xuất kết quả. Khi action cuối thất bại nhưng đã xác nhận dọn sạch Job, coordinator có thể trả nguyên byte của incumbent đã commit và vẫn phải kịp hạn cuối. Nếu trạng thái dọn tiến trình còn bất định, coordinator dừng dispatch và kết thúc fail-closed. [Mã chia lease](../../../src/adagraph_nest/r07/v064_reliability.py) · [Coordinator](../../../src/adagraph_nest/r07/v064_portfolio.py)

## Các mốc trong một action

| Mốc theo đồng hồ monotonic | Điều kiện chuyển bước |
| --- | --- |
| `search_cutoff` | Native search chịu hạn thực thi của Job. Khi runner hết thời gian, nó yêu cầu terminate và chuyển sang xác nhận dọn cây tiến trình. |
| `search_cleanup_deadline` | Khoảng dự phòng để dọn Job search trước khi dùng proposal. Adapter phải cung cấp trạng thái cleanup có căn cứ. |
| `conversion_cutoff` | Đọc certificate, chuyển đổi và ghi xong candidate trong thư mục mới. Verifier phải được phép launch trước mốc này. |
| `token_cutoff` | Runner phải quan sát verifier root thoát thành công trong hạn thực thi. Token đã flush vẫn bị loại nếu root timeout. |
| `cleanup_deadline` | Xác nhận Job verifier đã dọn sạch và runner đã trả về. Có thể hoàn tất bước này sau `token_cutoff` nếu root đã thoát đúng hạn. |
| `action_deadline` | Parent đọc lại và đối chiếu token, rồi commit nếu có tăng số bộ. Receipt dùng đúng lease của action đang chạy. |
| `final_deadline` | Parent dành khoảng cuối cho ghi và flush stdout. Job ngoài vẫn kiểm thời gian thực tế và xác nhận dọn cây tiến trình. |

`LeasePlanner` cắt action tại mốc nhỏ hơn giữa cuối lát thời gian được xin và `final_deadline − final_pad_seconds`. Nó chỉ cấp lease nếu các phần dự phòng còn chừa ít nhất 1 giây search theo mặc định. Ở coordinator A5, phần dự phòng ban đầu là 0,35 giây cho chuyển đổi và staging, 1,25 giây cho verifier, 0,30 giây cho mỗi Job cleanup, 0,15 giây cho parent đọc token và commit. Khoảng dành cho xuất kết quả mặc định là 0,75 giây. Trong manifest 120 giây, solver nhận 118,75 giây và Job ngoài dành riêng 0,35 giây để cleanup. Hai lớp dự phòng được ghi riêng để đọc đúng clock khi replay. [Planner và các giá trị mặc định](../../../src/adagraph_nest/r07/v064_reliability.py) · [Manifest A5](../../../scripts/r07/v064_campaign.py)

Với chuyển đổi, kiểm định và cleanup, planner lấy giá trị lớn hơn giữa sàn tương ứng và 1,25 lần quan sát lớn nhất trong tối đa tám mẫu gần nhất của từng loại. Một verifier timeout đóng góp thời lượng đã được cấp đến execution cutoff như cận dưới của chi phí cần thiết. Mẫu chi phí chỉ có hiệu lực trong invocation hiện tại. Phần dự phòng tăng có thể thu ngắn search hoặc khiến planner từ chối action tiếp theo. [Cập nhật dự phòng và censoring](../../../src/adagraph_nest/r07/v064_reliability.py)

## Chuỗi kiểm định và commit

1. Verifier chạy trong Job riêng và đọc chính byte candidate đã được staging. Worker yêu cầu `hybrid-fit`, với đường fallback reference của worker khi không dùng được native. Parent chỉ đọc token có nguồn từ thư mục mới và một lần chạy verifier đã qua các kiểm tra deadline, mã thoát và cleanup. [Worker kiểm định](../../../src/adagraph_nest/r07/v063_verify_worker.py)
2. Token phải đúng phiên bản và model R0.7, khớp problem digest và SHA-256 của candidate. Parent đối chiếu verdict `VALID`, quota mục tiêu nếu có, cận số bộ và WA theo số bộ. Với action không khóa target, token phải xác nhận một số bộ dương trong cận. Chỉ kết quả tăng quota trong lease hiện tại mới thay incumbent. [Đọc token và admission](../../../src/adagraph_nest/r07/isolated_verify.py) · [Kiểm token và commit](../../../src/adagraph_nest/r07/v064_reliability.py)
3. Sau khi commit trong bộ nhớ, coordinator ghi con trỏ `incumbent-receipt.json` bằng thao tác thay file trong cùng thư mục làm việc của invocation. Con trỏ trỏ đến bản candidate đã kiểm định, kèm quota và digest, để audit. Đường xuất cuối dùng byte của incumbent trong bộ nhớ với giới hạn kích thước R0.7 và kiểm thời gian sau khi flush. [Ghi con trỏ và xuất stdout](../../../src/adagraph_nest/r07/v064_portfolio.py)
4. Harness chạy Python reference recheck độc lập trên stdout sau khi Job ngoài qua các điều kiện terminal. Một token chẩn đoán hoặc một commit trong trace riêng lẻ không cấp điểm. [Quy tắc chấm của harness](../../../src/adagraph_nest/r07/benchmark.py)

## Bằng chứng và phạm vi

Bộ test reliability đã chạy trên Windows. Receipt cho thấy một verifier dùng DLL đã pin trả token đúng byte, một verifier giả lập flush token rồi bị terminate được Job xác nhận dọn sạch, và một coordinator tổng hợp từ chối dispatch muộn rồi trả nguyên byte nghiệm cũ. Chi tiết phân biệt test chạy với Job thật và test dùng runner giả nằm trong [hồi quy deadline và cleanup](DEADLINE_CLEANUP_REGRESSION.md).

D3 đạt 320/320 lượt hợp lệ, tất cả deadline và cleanup được xác nhận. D4 replay hai input lỗi với seed gốc đạt 6/6, gồm cả đối chứng cũ. Các lượt đo này xác nhận reliability trong phạm vi panel. Fault injection chứng minh hành vi fail-closed khi chưa xác nhận cleanup và giữ incumbent khi action lỗi đã được dọn trên các fixture kiểm thử. [Ledger](EXPERIMENT_LEDGER/results.csv) · [Controlled replay](CONTROLLED_REPLAY.md)
