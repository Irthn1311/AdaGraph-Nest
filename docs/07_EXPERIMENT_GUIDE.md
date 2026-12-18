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

Với A0–A1 lịch sử, `CASE_REGISTRY.json` cũ dùng alias. Chỉ laptop có manifest gốc biết tên chính thức của 44 ca. Không suy đoán từ mã alias. Chạy từ repo trên laptop sau khi campaign đã đóng:

```powershell
python scripts/r07/export_team_results.py --stage E:/DuAn/AdaGraphNest_DHQT/experiments/V061/A0-A1 --output experiments/V061/A0-A1/team-readable
```

Nó tạo `CASE_REGISTRY_READABLE.json` và `BENCHMARK_RESULTS.csv` cho các phase đã hoàn tất, chỉ xuất official development, không xuất raw geometry, holdout, hash, đường dẫn máy cá nhân. Có thể commit riêng hai tệp xuất này vào repo. Không ghi đè manifest hoặc ledger lịch sử.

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
