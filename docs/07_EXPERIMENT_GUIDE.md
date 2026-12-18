# 07 — Hướng dẫn thực nghiệm

## Mỗi phép đo cần khóa

Input/hash, code commit, backend pin/build/SHA256, recipe, seed, outer budget, process affinity/core class, internal threads, memory cap, independent verifier identity và output hash. Ghi mẫu development/holdout, thứ tự chạy, host và các thất bại.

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

Manifest, schedule, ledger, aggregate, raw stdout hash, independent token, version/model, report và SHA256SUMS. Public chỉ share source và compact de-identified evidence; private archive lưu theo quyền. Giữ ledger lịch sử và đọc lại remote sau push.
