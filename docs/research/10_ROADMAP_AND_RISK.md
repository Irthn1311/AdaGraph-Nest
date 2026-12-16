# 10 — Roadmap, chiến lược thi và rủi ro

Không đưa deadline ngày tháng chưa có xác nhận. Thứ tự dưới đây là dependency, không phải lịch cứng; user quyết định thời gian. Chờ chuyển sang máy người dùng trước khi triển khai solver thực sự.

## R0 — Research foundation hiện tại
[X] Xác minh README BTC, repo trạng thái.
[X] Đọc lại pilot P1 và mô tả 12 file mẫu.
[X] Targeted scoping review 10 trục, kiến trúc, hypothesis, evaluation.
[ ] Full-text critical papers (GeoNest, Sparrow v4, Smart Nesting, periodic repeated assortment, R26).
[ ] Xác minh thể lệ đầy đủ, checker, ngoại viện/thư viện/model; không nộp thử khi chưa có consent.
[ ] User review, chọn scope engineering phù hợp deadline.

## R1 — Khi sang máy của người dùng
- Inventory CPU/GPU/RAM/OS, toolchain, cloned repo, branch & SHA; không giả định cấu hình.
- Review local P0/P1 archives và Git reference prototype; không merge bừa. Freeze baseline snapshot.
- Confirm Rust/Python/C++ capabilities, external package license, pin dependencies, official runner spec. Nếu không cho thư viện: build compliant path.
- Full 1000 train data profile + family split, official validation tests, deadline harness. Fast constructor fallback, correct adapter.
**Exit:** official checker parity hoặc explicit gap, valid outputs, reproducible timer. Việc blocker là correctness không phải tuning.

## R2 — Strong baseline and search architecture
- B0 vs contact, B1 adapted vs direct target B1F, optimize target/warm start; 15/30s dev screen, only strongest actors.
- Implement motif catalog và soft instance seeding; H2 test.
- Implement deficit direct/single then graph joint with fair random LNS comparator; H1 test.
- Integrate via shared state/budget instead of separate pipeline copies.
**Exit:** at least one mechanism with legitimate signal, no deadline failure. Nếu không, improve baseline/profile before add more AI.

## R3 — Adaptive control và native optimization
- Rule router vs fixed schedule; if signal and traces, ALNS/bandit; no deep training default.
- Profile actual CPU/heap/geometry, optimize hotspots only. Avoid premature native rewrite. GPU optional only if competition permits and profiling shows feasible benefit.
- Run heldout 30/60/120, seeds, official validator. Choose simplest strongest. 
**Exit:** robust improvement over best allowed reference, or choose reference if no gain.

## R4 — Contest readiness
Pin executable/args, build packaging offline, fallback output, deadline hardening. Full dry run and scores, failure cases, documentation and presentation. Use evidence ladder: verified results, not claim unsupported model. Public competition rules allow sharing? Confirm before exposing restricted data/test/third-party source. Never submit invalid output knowingly.

## Risk register
| Rủi ro | Mức | Cách giảm |
|---|---|---|
| Sai luật external solver/training | critical | hỏi BTC, compliant fallback, license audit |
| Checker mismatch 1mm hoặc rounding | critical | original geometry independent + official parity |
| Hard time exceeded | critical | end-to-end watchdog and atomic incumbent |
| Prototype biased toward 12 samples | high | new heldout family split, paired |
| Graph/AI complexity no payoff | high | ablation, remove losing arms |
| Over-restrict motifs | high | soft/dissolve, no-motif comparison |
| f32 / circle approximation loses quality or validity | high | f64 export, exact shape validation, margin sweep |
| Larger instances >1k copies | high | bound candidate pool, cache per type, spatial index, memory caps |
| Parallel overhead/OS variance | high | hardware-specific tests, same worker count |
| Novelty overlap GeoNest | high scientific | full paper comparison, honest contribution wording |
| No official checker access | high | synthetic and independent cross-check, explicitly no official assurance |
| Deadline unknown | high | verify dates, prioritize robust baseline, defer neural training |

## Thi và nghiên cứu là hai mục tiêu liên quan nhưng khác
- Thi: best valid score, time, ổn định; có thể dùng heuristic đơn giản nếu tốt nhất.
- Nghiên cứu: causal question, mechanism, comparison and reproducibility; cần thêm literature/ablation.
- Không ưu tiên GNN/agent label vì xu hướng. Có thể gọi hệ thống adaptive/agentic loosely nhưng kiến trúc cốt lõi là optimization controller; không tự cập nhật model weights nếu rule-only.
