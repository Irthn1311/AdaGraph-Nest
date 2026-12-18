# Agent working agreement — AdaGraph-Nest

Áp dụng cho các agent làm việc trong repository. Đọc START_HERE.md, RESEARCH_PRINCIPLES.md, docs/09_ROADMAP.md và docs/10_TEAM_WORKFLOW.md. Đây là nguyên tắc repository; yêu cầu cụ thể của người dùng/maintainer có quyền ưu tiên.

## Trước khi chỉnh sửa

- Kiểm tra git status, branch, HEAD và worktree. Không reset hoặc xóa thay đổi của người khác.
- Xác định campaign, lane, baseline, test và contract cần giữ. Dùng branch/worktree riêng; không tự ghi đè main/tag/evidence branch.
- Đọc source và test hiện tại. Tài liệu thiết kế R0.7 là lịch sử/contract; tình trạng phải lấy từ checkpoint và report mới nhất.
- Không động vào worker đang chạy, local ledger, benchmark locks hoặc private artifact nếu không được giao.
- Nếu dùng nhiều agent, giao ownership file rõ ràng; controller tích hợp, đo và giải quyết xung đột.

## Correctness

- Quota hoàn chỉnh, no reflection, clearance và output đúng schema R0.7; không đổi model ngầm.
- Chỉ commit incumbent đã được kiểm định độc lập đúng byte trước deadline. Giữ bản hợp lệ cũ nếu proposal thất bại.
- Native certificate, finite pool UNSAT, heuristic miss, timeout và global proof là những trạng thái khác nhau.
- BKS/holdout không được dùng làm lookup hay tuning input của solver.
- Tách stdout output khỏi stderr/trace. Không dùng network khi giải input dự thi.
- Native acceleration phải có parity và fail-closed khi chưa chắc chắn; không thay exact rational bằng double và mặc định tương đương.

## Bằng chứng

- Dùng tên file/ID chính thức cho development, không tạo alias/HMAC ngẫu nhiên hay yêu cầu người chạy thử điền SHA thủ công. Xuất bảng kết quả theo input, arm, seed và WA. Harness lưu metadata tự động; giữ integrity checks nội bộ và các manifest lịch sử để không đổi điểm.
- Dùng `results.csv` để xem tên input, thuật toán, seed, ngân sách, số bộ, WA, runtime và trạng thái. Khi tái xuất lịch sử, lấy tên từ manifest nguồn; ghi kết quả xuất riêng.
- Cố định phiên bản source/backend, input, seed, deadline và lớp tài nguyên khi so ghép cặp.
- Phân biệt exploratory, development, validation, official; ghi mọi attempt thất bại và penalty.
- Không tuyên bố speedup end-to-end từ microbenchmark, không tuyên bố performance từ unit tests.
- Không chỉnh historical ledger để thay điểm; hậu kiểm sau deadline chỉ dùng diagnostic.
- Ghi rõ phần thực sự chạy, phần skip, phần chưa xác minh. Không bịa số liệu hay trạng thái remote.

## Kết thúc task

Chạy test phù hợp, báo lệnh và kết quả thực, danh sách thay đổi, giới hạn, provenance, reproducible steps và đề xuất tiếp theo. Công bố nhánh được phép, xác minh commit/đọc lại remote, giữ main ổn định trừ khi maintainer duyệt merge. Không publish private data, secret, binary hoặc candidate chưa được phép.
