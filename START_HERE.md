# Bắt đầu với AdaGraph-Nest

Chào thành viên mới. Mục tiêu là giải bài toán nesting theo số bộ hoàn chỉnh, không phải chỉ tạo một demo đẹp hoặc tối đa mật độ mà bỏ quota.

## Level 1 — Nắm dự án (15–30 phút)

1. [README](README.md): trạng thái và kết quả mới nhất.
2. [Bài toán](docs/01_PROJECT_OVERVIEW.md): input, output, WA, clearance, deadline.
3. [Kiến trúc](docs/03_SYSTEM_ARCHITECTURE.md): luồng xử lý và vai trò từng lớp.
4. [Roadmap](docs/09_ROADMAP.md), [kết quả A2](experiments/V062/A2/REPORT_VI.md) và [A3–A4](experiments/V063/A3-A4/REPORT_VI.md).
5. [Kết quả và giới hạn](docs/08_RESULTS_AND_EVIDENCE.md) · [Known limitations](docs/12_KNOWN_LIMITATIONS.md).

## Level 2 — Bắt đầu đóng góp

```bash
git clone https://github.com/Irthn1311/AdaGraph-Nest.git
cd AdaGraph-Nest
git switch main
```

Đọc [CONTRIBUTING](CONTRIBUTING.md) và [Team workflow](docs/10_TEAM_WORKFLOW.md); tạo branch riêng trước khi sửa. Cài đặt theo [environment setup](docs/06_ENVIRONMENT_SETUP.md), chạy smoke test và xem [codebase map](docs/05_CODEBASE_GUIDE.md). Hướng dẫn này không giả định bạn có workspace riêng của chủ dự án.

Chọn lĩnh vực: C++ geometry/native, search/repair, bounds, adaptive policy, benchmark hoặc documentation. Đọc module và test liên quan, hỏi controller về ownership trước khi sửa code trùng lane.

## Chạy benchmark và xem kết quả

Dùng tên file input gốc và mở `results.csv` để so kết quả từng input. Harness tự ghi checksum. A0–A1 đã có bảng xuất từ manifest gốc gồm 276 dòng. [Hướng dẫn thực nghiệm](docs/07_EXPERIMENT_GUIDE.md#tên-input-và-kết-quả-dễ-đọc) · [Bảng A0–A1](experiments/V061/A0-A1/team-readable/BENCHMARK_RESULTS.csv)

Với A3–A4, bắt đầu từ bảng C3 fresh 120 giây. Dùng C4 để đọc kết quả trên một P-core và C5 để xem headroom 300 giây. Chọn cùng pha, lớp CPU và ngân sách khi so các arm. [Bảng C3](experiments/V063/A3-A4/INTEGRATED_120S_RESULTS.md) · [Chạy lại](experiments/V063/A3-A4/EXPERIMENT_LEDGER/README.md) · [C++ team-native](experiments/V063/A3-A4/TEAM_BRANCH_REVIEW.md)

Với A5, đọc theo thứ tự D0 kiểm thử tích hợp, D1 action có cùng witness, D2 sàng lọc, rồi D3 và D4 khi đã chốt. Xem bảng theo tên input chính thức. Dùng build provenance để tách Team-native v0.6.3, v4 và bản profiling độc lập. [Báo cáo A5](experiments/V064/A5/REPORT_VI.md) · [Ledger A5](experiments/V064/A5/EXPERIMENT_LEDGER/README.md)

## Level 3 — Nghiên cứu chuyên sâu

- [R0.7 walkthrough](research/r07/10_WALKTHROUGH_VI.md) rồi [blueprint](research/r07/00_READ_FIRST.md).
- [Research index](research/INDEX.md) để tìm paper, phản biện, thiết kế tiền nhiệm.
- [A0–A1 report](experiments/V061/A0-A1/REPORT_VI.md), [landscape](experiments/V061/A0-A1/PERFORMANCE_LANDSCAPE.md), [native audit](experiments/V061/A0-A1/NATIVE_SOLVER_AUDIT.md), [warm start](experiments/V061/A0-A1/WARM_START_FEASIBILITY.md), [prototype](experiments/V061/A0-A1/PROTOTYPE_RESULTS.md).

## Nếu dùng AI agent

Đưa agent [AGENTS.md](AGENTS.md), nói rõ branch/commit, nhiệm vụ, quyền sửa file, dữ liệu được phép dùng, ngân sách thực nghiệm. Yêu cầu đọc code/data thực tế thay vì suy luận từ tên thuật toán. Không giao agent tự push main hoặc sửa checkpoint trong lúc người khác chạy.

## Khi không có native backend hoặc dữ liệu

Bạn vẫn có thể chạy synthetic smoke, Python unit tests và đọc tài liệu. Tái lập kết quả lịch sử cần các manifest, bản pin backend và artifact tương ứng; liên hệ người quản lý dữ liệu để được cấp đúng phần có quyền chia sẻ.
