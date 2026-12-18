# AdaGraph-Nest

**Set-Aware Adaptive Graph-Guided Search for Irregular 2D Nesting**  
Dự án nghiên cứu và kỹ thuật cho IT Hackathon 2026.

**Checkpoint nghiên cứu hoàn chỉnh: v0.6.1 (A0–A1).** ADA-DO-02 / v0.6.2 đang triển khai riêng; chưa công bố kết quả A2. Đây là repository nghiên cứu, không phải bản nộp đã được bộ chấm chính thức xác nhận.

## Bắt đầu

- [START_HERE.md](START_HERE.md) — lộ trình đọc và bắt đầu cho thành viên mới.
- [Bài toán](docs/01_PROJECT_OVERVIEW.md) · [Cơ sở lý thuyết](docs/02_THEORETICAL_FOUNDATION.md) · [Kiến trúc](docs/03_SYSTEM_ARCHITECTURE.md) · [Thuật toán](docs/04_ALGORITHM_CATALOG.md).
- [Bản đồ code](docs/05_CODEBASE_GUIDE.md) · [Cài đặt và smoke test](docs/06_ENVIRONMENT_SETUP.md) · [Thực nghiệm](docs/07_EXPERIMENT_GUIDE.md).
- [Kết quả](docs/08_RESULTS_AND_EVIDENCE.md) · [Roadmap](docs/09_ROADMAP.md) · [Giới hạn](docs/12_KNOWN_LIMITATIONS.md).
- [CONTRIBUTING.md](CONTRIBUTING.md) · [AGENTS.md](AGENTS.md) · [RESEARCH_PRINCIPLES.md](RESEARCH_PRINCIPLES.md).

## Bài toán

Tối đa hóa số bộ hoàn chỉnh trên tấm 6000 × 1500 mm. Mỗi bộ cần đúng số bản sao của mỗi loại mảnh đa giác hoặc hình tròn. Cho phép xoay, không lật; khoảng cách giữa mảnh tối thiểu 1 mm theo đề, với mô hình dung sai cục bộ R0.7. Mục tiêu trên nhiều test là tổng waste area (WA) thấp; ngân sách nghiên cứu judge-like là 120 giây mỗi input. Cần xác nhận checker và quy định thực thi của BTC.

## Kết quả gần nhất — 12 input development, 120 giây

| Cấu hình | Bộ | WA (m²) |
|---|---:|---:|
| v0.5 Quota Ladder | 217 | 34.174606 |
| v0.6 Bound + Orthogonal | 214 | 35.366982 |
| v0.6.1 Cardinal + Direct | 246 | 24.672231 |

Giảm 30,24% WA so với v0.6 và 27,81% so với v0.5 trên cùng mẫu. A0–A1 báo cáo 276/276 lượt hợp lệ theo verifier tham chiếu, 549 test đạt / 25 skip. Một seed; cohort development đã được dùng chọn challenger; chưa chứng minh ưu thế trên toàn bộ 1.000 input hoặc trên bộ chấm chính thức. Xem [báo cáo gốc](experiments/V061/A0-A1/REPORT_VI.md) và [ledger](experiments/V061/A0-A1/EXPERIMENT_LEDGER/README.md).

## Kiến trúc

Python điều phối, kiểm định tham chiếu và thực nghiệm; PackingSolver C++ là solver native dẫn đầu quan sát được; Sparrow/Spyrrow Rust là backend đối chứng. Các engine D0–D6 và policy E0–E4 là cơ chế cạnh tranh, không bắt buộc mọi thành phần vào cấu hình cuối. Định hướng A2 là C++-first cho các hotspot đã đo, Python-driven cho research/intelligence; native verifier và warm start production vẫn đang nghiên cứu.

## Cài đặt nhanh

```bash
python -m pip install -e ".[test]"
python -m pytest tests/r07
python -m adagraph_nest.r07.solve --help
```

Môi trường đo tham chiếu là Windows. Những test cần backend native hoặc artifact lịch sử có thể skip khi chưa chuẩn bị. Hướng chạy synthetic smoke, giữ nguyên byte đầu ra và backend pin: [docs/06_ENVIRONMENT_SETUP.md](docs/06_ENVIRONMENT_SETUP.md). CLI root `python -m adagraph_nest` là prototype lịch sử, không phải entry point mới.

## Lịch sử và phạm vi công khai

[Research index](research/INDEX.md) giữ lịch sử P0–R0.7 và các chiến dịch hệ thống. [R0.7 blueprint](research/r07/00_READ_FIRST.md) là đặc tả nền tảng, không phải báo cáo tình trạng hiện tại. Checkpoint A0–A1: [a43d901](https://github.com/Irthn1311/AdaGraph-Nest/tree/a43d901feaa2644ccdb67d7897aa9290bb06266a).

Nguồn dataset: https://github.com/miqua2308/ITHackathon. Dữ liệu thô, bộ chấm chính thức, binary và private artifact không được mặc định phân phối cùng repo. Tôn trọng giấy phép, quy định BTC và provenance; không tuyên bố kết quả chính thức.
