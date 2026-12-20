# 10 — Phối hợp team

Các lane dưới đây là gợi ý ownership, không tự phân công người thật. Controller/maintainer xác nhận nhiệm vụ trước khi sửa.

| Lane | Kỹ năng | Phạm vi |
|---|---|---|
| Native C++ | CMake, C++, profiling, RAII | PackingSolver API, native verifier, warm/lifetime |
| Geometry | Computational geometry, math | Predicate, robust clearance, bounds, spatial index |
| Search / Graph | Optimization, graph, algorithms | D4/D5/D6, stagnation repair, LNS |
| Intelligence | ML, optimization | E0–E4, action support, censoring, policy |
| Infrastructure | Python, Windows, benchmark | Job Object, replay, provenance, deadline |
| Evidence / docs | Research, testing | Report, reproducibility, review, team onboarding |

## Handoff giữa lane

1. Task ID, base commit, mục tiêu, phạm vi file, API/contract.
2. Branch/worktree riêng, unit test và fixture tối thiểu.
3. Commit + mô tả kết quả, invocation/evidence và lỗi còn mở.
4. Controller tích hợp và chạy test/campaign đối chứng.
5. Bản tích hợp được review và giữ checkpoint.

## Khi nhiều agent làm cùng lúc

Không để nhiều agent sửa cùng file; nếu cần API, thống nhất interface trước và dùng mock. Không dùng cùng path output, SQLite writer hoặc benchmark slot. Trên máy dùng chung, báo resource requirements và đặt lịch benchmark controlled không trùng build nặng. Không đụng active job của người khác.

## Gửi review

Thay vì chỉ nói nhanh hơn, cung cấp:
- mục tiêu và baseline;
- case/seed/budget/resource;
- số bộ, WA, verdict, runtime;
- test pass/skip, negative result;
- commit/checker/backend pin;
- cách reproduce và giới hạn.

Đính kèm `results.csv` để reviewer đọc theo tên input gốc. Harness ghi provenance tự động. Với pha lịch sử, dẫn bảng xuất riêng và giữ ledger gốc làm bằng chứng.

Khi nhập thuật toán từ nhánh thành viên, ghi commit gốc, phần code được đánh giá và entry point dùng chung verifier. Chạy thử trên worktree riêng, rồi đo arm dưới cùng ngân sách và lớp CPU với đối chứng. Cập nhật manifest trước khi bắt đầu lượt ghép cặp. [Ví dụ team-native](../experiments/V063/A3-A4/TEAM_BRANCH_REVIEW.md)

Trong A5, kernel Team-native v4 và NestCore mỗi bên có provenance, CLI build riêng và arm cùng verifier R0.7. Probe, panel conditioned và benchmark anytime có bảng riêng. Khi đọc số liệu của các solver, bắt đầu từ kết quả ghép cặp rồi đối chiếu lượng action, deadline, cleanup và mức tài nguyên của pha. [Hướng dẫn build](../scripts/r07/v064_native_build.md) · [Bằng chứng A5](../experiments/V064/A5/TEAM_NATIVE_EXPANSION.md)

Khi bàn giao một pha chưa đóng, ghi manifest, commit solver, thư mục SQLite, số lượt terminal và trạng thái cleanup cuối. Đọc lại Job và tiếp tục theo manifest đã khóa. [Cách resume của A3–A4](../experiments/V063/A3-A4/EXPERIMENT_LEDGER/README.md)

PR có thể là code, test, report, survey hoặc design; xem [CONTRIBUTING](../CONTRIBUTING.md). Holdout do controller khóa, private data chỉ chia theo quyền. Không phải mọi thành viên cần raw artifact hay truy cập máy chủ.
