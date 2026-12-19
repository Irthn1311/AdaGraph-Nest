# 07 — Hướng dẫn thực nghiệm

## Mỗi phép đo cần khóa

Tên file input chính thức, phiên bản thuật toán/backend, recipe, seed, ngân sách ngoài, CPU/RAM, verifier, trạng thái và kết quả. Harness tự ghi thông tin kỹ thuật để đối chiếu; người chạy thử không cần nhập SHA-256 hay đổi tên input. Đối với phép đo đã khóa lịch sử, giữ nguyên cấu hình cũ.

## Phân loại phép thử

- Fixture/unit: correctness và boundary.
- Microbenchmark: chi phí từng kernel, không phải end-to-end.
- Fixed-target matched: cùng k/input/seed/budget, đo đạt target.
- Anytime: verified gain theo thời gian, số bộ và WA cuối.
- Conditioned repair/warm: cùng snapshot nguồn; không tính là end-to-end khi chưa cộng tạo nguồn.
- Controlled: matched resources, tránh nhiễu.
- Throughput: nhiều worker để lấy số liệu nhanh, profile phải ghi riêng.
- Long horizon >120 giây: tìm headroom, BKS; không gọi là kết quả thi.

## Hạ tầng

```bash
python -m adagraph_nest.r07.benchmark --help
python -m adagraph_nest.r07.v06_parallel --help
python scripts/r07/v061_measure.py --help
```

Dùng manifest đúng schema của commit đang chạy; xem [v0.5 public reproduce](../research/system-v05/PUBLIC_REPRODUCE.md) và [A0–A1 landscape](../experiments/V061/A0-A1/PERFORMANCE_LANDSCAPE.md). Những script campaign có private workspace dependency thì không chạy bừa bằng đường dẫn giả.

## Tên input và kết quả dễ đọc

Dùng ID gốc `set_000123` và đường dẫn `set_000123.json`. Ví dụ một case trong manifest mới (giữ các trường ngân sách và arm như `benchmark --help`):

```json
{"id":"set_000123","input":"data/set_000123.json","split":"development","family":"contest-training","target_k":2}
```

Không yêu cầu trường `sha256`. Nếu cần khai báo backend/script trong arm, dùng `"artifacts": ["path/to/solver.exe"]`. Hàm chạy tự ghi nhận file thực tế. `argv[0]` là đường dẫn chương trình thật; `python.exe` chỉ là interpreter trên Windows, không mã hóa tên file. Windows Job Objects vẫn là hạ tầng đo chính của R0.7.

Sau mỗi lượt benchmark, đọc `results.csv` (input, arm, seed, budget, status, kits, WA m², thời gian). Các ledger đầy đủ vẫn được tạo tự động nhưng không phải thứ thành viên cần đọc để xem kết quả.

[Bảng A2](../experiments/V062/A2/EXPERIMENT_LEDGER/results.csv) ghi riêng B1, B2, warm E-core và replay một P-core. Lọc theo phase trước khi so hai arm.

[Bảng A3–A4](../experiments/V063/A3-A4/EXPERIMENT_LEDGER/results.csv) ghi cả dispatch, gain và khoảng cách tới BKS. C1 có các phép thử snapshot đã chuẩn bị. C2 là screen, C3 dùng fresh 120 giây và C4 đo trên một P-core. Xem lựa chọn case, source và lệnh dựng manifest trong [ledger A3–A4](../experiments/V063/A3-A4/EXPERIMENT_LEDGER/README.md).

Với A0–A1, bản xuất có tên gốc của cả 44 ca đã khóa và 10 ca bổ sung chỉ thuộc factorial 12 giây. Bảng CSV giữ đủ 276 lượt từ bảy pha đã đóng. Các ledger lịch sử dùng định danh đã khóa tại thời điểm đo. [Danh mục tên chính thức](../experiments/V061/A0-A1/team-readable/CASE_REGISTRY_READABLE.json) · [Bảng kết quả](../experiments/V061/A0-A1/team-readable/BENCHMARK_RESULTS.csv)

Có thể tái xuất trên máy có manifest và ledger gốc. Chọn thư mục đầu ra mới:

```powershell
python scripts/r07/export_team_results.py --stage "$workspace/experiments/V061/A0-A1" --output team-export-new
```

Script xuất các ca official development từ pha đã hoàn tất. Hai tệp chạy lại chứa tên file, metadata phân tầng và điểm. Dữ liệu hình học, nghiệm, holdout, hash kỹ thuật và đường dẫn máy cá nhân nằm trong bộ bằng chứng cục bộ theo quyền chia sẻ. Manifest và ledger gốc giữ nguyên.

## Chấm điểm và bằng chứng

- Exact-byte independent recheck là authority trong harness R0.7.
- Admission đúng hạn mới tính nghiệm; retrospective recheck không sửa điểm cũ.
- Ghi status valid, invalid, unknown, deadline, cleanup, empty, timeout. Lỗi terminal tính WA toàn tấm.
- Tổng WA trên matched blocks, k, win/tie/loss, utilization, gap BKS/bound và per-stratum.
- Ghi time-to-first/best, plateau, native time, verifier wall, CPU, peak memory, transfer/certificate.
- BKS chỉ là archive nghiệm tốt nhất đã kiểm; U là cận chứng nhận. Không dùng BKS lookup trong solver.
- Prefix giây 120 của run 300 giây là trace, không thay fresh run 120 giây.

Không trộn P/E/SMT hoặc mức tải khác nhau để claim speedup. Test pass không chứng minh chất lượng search. Đóng freeze, holdout độc lập và full1000 chỉ sau qualification; không khởi động full benchmark khi A2 đang tối ưu.

## Xuất bằng chứng

Ưu tiên công bố bảng kết quả theo tên input development gốc, cấu hình và cách chạy. Manifest, schedule, ledger, token và metadata kỹ thuật được lưu tự động để kiểm chứng khi cần. Không bắt team nhập hay đối chiếu checksum thủ công; không công khai holdout chưa được phép, secret hay raw artifact hạn chế phân phối. Giữ lịch sử không sửa điểm.
