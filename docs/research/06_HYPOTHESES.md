# 06 — Giả thuyết và cách bác bỏ

Mọi H bên dưới đều so sánh paired, cùng input/seed/worker/time/validation, không chạy chỉ một case đẹp. Primary outcome: valid n (hay WA nếu gộp hợp lệ); secondary: time-to-best, actual runtime, valid rate. Đo surrogate chỉ để hiểu cơ chế. Test độc lập không dùng để tune. Ngưỡng gain tối thiểu cho go/no-go sẽ khóa trên dev sau khi biết scoring; không đặt ngưỡng theo kết quả test.

| H | Can thiệp | Cơ chế dự kiến | Đối chứng công bằng | Khi bác bỏ/giảm ưu tiên |
|---|---|---|---|---|
| H1a | n+1 warm start / harvest + direct/single | tái dùng layout gần hợp lệ | B1 + extra time/restart; no-harvest | gain bằng hoặc kém đối chứng, tác dụng chưa bền |
| H1b | joint graph chọn blocker union | cùng sửa nhiều deficit cạnh tranh pose | H1a; random LNS cùng B, k; greedy union | không vượt single/size-matched; overhead lớn; case ít |
| H2 | soft pair/multi-type motifs | reuse quan hệ hình học, giảm candidate load | cùng contact builder no motif; rigid motif | chỉ có dense motif riêng nhưng giảm valid n; boundary loss |
| H3 | rule → ALNS/bandit | dùng compute đúng operator | fixed schedule, uniform random, best single tune trên dev | reward surrogate không chuyển thành n; test degradation |
| H4 | cached features + spatial index | nhiều move hơn / giây | same algorithm no cache, deterministic output checks | stale index, false feasible, giảm quality ở equal time |
| H5 | direct fixed-sheet global separation, adaptive target | bỏ phí tối ưu chiều dài dư, reuse incumbent | B1 strip target, same backend | direct global kém cross-family hoặc API không ổn định |

## Causal diagnostics
- Với H1, phân biệt deficit count, deficit area và unique types; ejection count, union blocker ratio, reinsertion success, time until valid n+1. Lưu state trước operator và action budget.
- Với H2, đo coverage motif (bản sao khớp pattern), phần pattern bị phá, thời gian generation/cache, density seed, số build attempts, valid n cuối. Cùng khởi tạo và geometry checks để tách hiệu quả.
- Với H3, đo trace action availability, selected, thời gian, validated progress, timeout; so offline oracle upper envelope từ arm-alone chỉ làm tham chiếu, không implement oracle dùng tương lai.
- Với H4, record collision query count, narrow-phase ratio, index-update time, memory, cache hit. Chạy stress near-touch trước profile.
- Với H5, time spent finding first incumbent vs improving + target failure history. Không xem heuristic failure là negative certificate.

## Decision hierarchy
1. Bất kỳ invalid output nào là blocker correctness, không lấy gain bù lỗi.
2. Screening: phát hiện tín hiệu trên dev; giữ tất cả kết quả kể cả xấu.
3. Nếu có tín hiệu: khóa code/config và chạy common held-out; đủ cặp có ích, không chỉ mean của 1 seed.
4. Nếu yếu: tắt module. Nếu lợi ích phụ thuộc subgroup, định nghĩa feature và selector trên dev rồi kiểm test. Không đổi tiêu chí sau khi xem test.
5. Chỉ tiến tới GNN/RL nếu controller rule/bandit còn gap lớn, trace đủ, deadline và luật cho phép. Học không phải yêu cầu thi.
