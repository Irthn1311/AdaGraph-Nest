# AdaGraph-Nest

**Set-Aware Adaptive Graph-Guided Search for Irregular 2D Nesting**  
Dự án nghiên cứu và kỹ thuật cho IT Hackathon 2026.

**v0.6.3 · A3–A4** tích hợp admission native và tìm kiếm từ incumbent đã xác minh. Trong C3 fresh 120 giây, hybrid warm-angle giảm WA 32,21% trước Cardinal-Direct A1 trên 32 input development và hai seed. [Báo cáo A3–A4](experiments/V063/A3-A4/REPORT_VI.md) · [Checkpoint A2](experiments/V062/A2/REPORT_VI.md)

## Bắt đầu

- [START_HERE.md](START_HERE.md) — lộ trình đọc và bắt đầu cho thành viên mới.
- [Bài toán](docs/01_PROJECT_OVERVIEW.md) · [Cơ sở lý thuyết](docs/02_THEORETICAL_FOUNDATION.md) · [Kiến trúc](docs/03_SYSTEM_ARCHITECTURE.md) · [Thuật toán](docs/04_ALGORITHM_CATALOG.md).
- [Bản đồ code](docs/05_CODEBASE_GUIDE.md) · [Cài đặt và smoke test](docs/06_ENVIRONMENT_SETUP.md) · [Thực nghiệm](docs/07_EXPERIMENT_GUIDE.md).
- [Kết quả](docs/08_RESULTS_AND_EVIDENCE.md) · [Roadmap](docs/09_ROADMAP.md) · [Giới hạn](docs/12_KNOWN_LIMITATIONS.md).
- [CONTRIBUTING.md](CONTRIBUTING.md) · [AGENTS.md](AGENTS.md) · [RESEARCH_PRINCIPLES.md](RESEARCH_PRINCIPLES.md).

## Bài toán

Tối đa hóa số bộ hoàn chỉnh trên tấm 6000 × 1500 mm. Mỗi bộ cần đúng số bản sao của mỗi loại mảnh đa giác hoặc hình tròn. Cho phép xoay, không lật; khoảng cách giữa mảnh tối thiểu 1 mm theo đề, với mô hình dung sai cục bộ R0.7. Mục tiêu trên nhiều test là tổng waste area (WA) thấp; ngân sách nghiên cứu judge-like là 120 giây mỗi input. Cần xác nhận checker và quy định thực thi của BTC.

## Đối chứng A0–A1 · 12 input development, 120 giây

| Cấu hình | Bộ | WA (m²) |
|---|---:|---:|
| v0.5 Quota Ladder | 217 | 34.174606 |
| v0.6 Bound + Orthogonal | 214 | 35.366982 |
| v0.6.1 Cardinal + Direct | 246 | 24.672231 |

Giảm 30,24% WA so với v0.6 và 27,81% so với v0.5 trên cùng mẫu development một seed. A2 tiếp tục với 24 ca ở 120 giây, nơi Cardinal-Direct đạt 482 bộ và WA 45,819171 m². [Báo cáo A0–A1](experiments/V061/A0-A1/REPORT_VI.md) · [Kết quả ghép cặp A2](experiments/V062/A2/INTEGRATION_ABLATION.md)

## A3–A4 · 32 input development, hai seed, 120 giây

| Cấu hình | Bộ | WA (m²) |
|---|---:|---:|
| Cardinal-Direct A1 | 988 | 181.250862 |
| Parent hybrid-fit | 1.181 | 129.347847 |
| Warm hybrid | 1.190 | 123.897037 |
| Hybrid warm-angle | **1.191** | **122.864795** |

C3 giữ điểm phạt của hai lượt lỗi. Hybrid warm-angle hợp lệ ở cả 64 lượt. Parent hybrid-fit có WA thấp hơn trên tập con 62 block mà cả bốn arm đều hợp lệ. [Kết quả 120 giây](experiments/V063/A3-A4/INTEGRATED_120S_RESULTS.md) · [Điểm theo input](experiments/V063/A3-A4/EXPERIMENT_LEDGER/results.csv)

## ADA-DO-04 · A5

Nhánh nghiên cứu A5 bổ sung lease riêng cho search, kiểm định và cleanup, thử Team-native v4 của Khoa, NestCore của Phát và các policy P0–P6. Báo cáo A5 ghi điểm theo input và tách fixture, can thiệp trên cùng bố cục, sàng lọc 30 giây và benchmark fresh 120 giây. [Báo cáo A5](experiments/V064/A5/REPORT_VI.md) · [Cách tái lập](experiments/V064/A5/ADAPTIVE_PORTFOLIO_DESIGN.md)

D3 có 320/320 lượt hợp lệ. Parent hybrid-fit dẫn đầu với 1.207 bộ và WA 120,922323 m². Direct reliable kém một bộ và được giữ làm cấu hình dự phòng cho qualification A6. [Bảng fresh 120 giây](experiments/V064/A5/INTEGRATED_120S_RESULTS.md) · [Pin ứng viên](experiments/V064/A5/FINAL_CANDIDATE_REGISTER.md)

## Kiến trúc

Python điều phối, kiểm định tham chiếu và thực nghiệm. PackingSolver C++ cung cấp Cardinal-Direct và movable warm search. Sparrow/Spyrrow Rust là backend đối chứng. `v063_hybrid` có admission native opt-in và các operator từ cùng incumbent đã kiểm định. `team-native` là đối chứng C++ thử nghiệm qua Windows Job. Các engine D0–D6 và policy E0–E4 được chọn theo bằng chứng thực nghiệm. [Kiến trúc bộ điều phối](experiments/V063/A3-A4/HYBRID_COORDINATOR_DESIGN.md) · [Tích hợp nhánh thành viên](experiments/V063/A3-A4/TEAM_BRANCH_REVIEW.md)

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
