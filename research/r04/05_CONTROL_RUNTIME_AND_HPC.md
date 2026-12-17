# Điều phối, thời gian, tài nguyên và tính thích nghi

## 1. Deadline là invariant, không phải cảm tính
Giới hạn đề 120s/test. Chưa có thông tin hoàn chỉnh về hardware/runner/checker; thiết kế tính wall clock monotonic kể từ điểm sớm nhất ứng dụng có thể quan sát invocation, gồm parse, initialization, worker launch, candidate generation, solver, verify, serialization và output flush. Nếu judge tính từ trước entrypoint, measure external harness từ parent launch đến exit; reserve startup overhead. Không tính chỉ solver core time rồi claim 120s.

Bộ supervisor sở hữu t_start, T_limit, deadline, resource ledger, best bytes. API budget là hard deadline absolute + allocation hint, không phải mỗi engine riêng 120s. Reserve T_finish gồm shutdown/child kill, independent verification cần thiết, final write/flush, overhead và margin. Đo p50/p95/p99 từng thành phần, input complexity, topology, max bytes; chọn conservative reserve ban đầu và cập nhật từ thực nghiệm offline trên máy. Không có số T_finish thật ở R0.4; không khóa phase time bằng con số chưa đo. Có thể dừng search sớm khi best đạt cận chứng nhận.

```text
remaining = deadline - now
search_allowance = remaining - finish_reserve
if search_allowance <= 0: stop workers; emit verified bytes
allocate engine time within search_allowance and available CPU/memory
engine checks cooperative stop; parent enforces hard worker cutoff
on proposal: estimate verify cost; if cannot finish safely keep previous bytes
commit only after independent verifier completes successfully
```
Không đợi hung child vô hạn: cooperative cancellation trước, kill/reap theo OS và containment. Parent không thực hiện blocking IPC trong closeout nếu child có thể deadlock. Không ghi partial official JSON từ worker. Nếu runner yêu cầu output file chứ không stdout, dùng atomic replace theo runner; kiểm protocol trước. Đề xác định {"placements":[]} hợp lệ; để nhận n=0 hợp lệ thì invocation vẫn phải hoàn thành đúng hạn, đúng protocol. Killed parent, host contention, unexpected I/O vẫn có rủi ro, không claim guaranteed no timeout.

## 2. Tại sao không chọn tất cả engine cùng lúc?
Parallel CPU không miễn phí. Khi tăng số lane, mỗi lane giảm số core và cache bandwidth; nested parallelism làm oversubscribe; shared state lock có thể đắt hơn gain. Policy partition CPU tokens B (do environment/contest khai báo, không tự chiếm quá mức) và memory bound M; engine adapter khai báo internal thread count, solver thread pools, BLAS/env vars. Mỗi allocation có {wall_deadline, cpu_tokens, memory_cap, candidate_cap, rng_stream}. Child inherit CPU affinity nếu supported, track real threads và RSS. Đối chứng matched cả time, CPU, memory, machine, input; nếu profile dùng 8 threads và comparator 1, phải ghi rõ, không quy gain hết cho mechanism.

| Kiểu song song | Khi dùng | Điều kiện |
|---|---|---|
| Independent portfolio lanes | engine heterogeneity | immutable input, từng incumbent certify, tổng B |
| Within-engine parallel | solver native optimized | thread cap; compare same core allocation |
| Task parallel candidate generation | geometry queries độc lập | no nondeterministic mutation; deterministic reduction option |
| GPU batch surrogate | chỉ sau đo lợi ích | judge hardware, offline dependency, compare CPU; verifier vẫn exact |
| Offline massive sweeps | huấn luyện/benchmark PC | tách khỏi runtime; ghi source/data splits |

Ưu tiên modular process boundaries ở external backend, thread/pool ở geometry nếu implementation hợp. Không cần distributed system/cloud runtime, không gọi external network.

## 3. High-performance computing (tính toán hiệu năng cao)
AABB + spatial index, batch pose transforms, SoA/AoS tùy profiler, reuse scratch buffers, reserve arrays, avoid repeated full-copy when snapshot persistent; nhưng immutable/public contract vẫn giữ. Candidate pool lazy, exact pair check on demand; graph edges store bitset khi dense, adjacency khi sparse, unknown represented explicitly. Chọn theo measured density, memory, CPU cost. Clique generation cũng tính thời gian. Cache static keys đầy đủ, bounded eviction; dynamic index incremental với revision and rebuild verification. Motif storage chỉ local valid relative poses; transform global vẫn kiểm.

Chi phí phải phân rã:
- parse/canonicalization; shape prepare; candidate enumeration; broad/narrow geometry; graph edges; clique building/max flow; exact solve; ranker/route; continuous refine; verify/serialize; IPC/startup.
- counters: queries, exact fallback, cache hit/miss false hints, pool/edge counts, blocker size, branch failures, n progress, workers, peak RSS, CPU/wall.
- nếu optimizer tăng n nhưng raw runtime tốn hơn, official endpoint vẫn có thể thắng; tie-break chỉ là official elapsed khi WA tie theo luật; time-to-best là diagnostic không thay final elapsed.

Caps không cố định theo token hay số ngày; dựa tài nguyên thực và adaptation, ghi config. Khi memory pressure, giảm pool/edge/caches có scope heuristic; không prune globally. Chạy verifier trên serialized final layout với safe spatial skip; compare all-pairs reference ở test.

## 4. Decision model (mô hình quyết định) nội bộ
**Observation**: target k, verified n, deficits, release breadth, candidate count/type, flow ratio/scarce cut features, collision density, void estimates, shape mix/concavity, geometry cost, engine progress trend, remaining time/memory/CPU, state age, recent action outcomes. Tránh feature lấy future best b hay test identity. Shape difficulty heuristic cần calibration, không label là probability nếu chưa calibrate.

**Actions**: select engine, snapshot, target, pool size/angles, neighborhood release, refill mode, restart or certify and stop. Eligibility mask: engine contract support? compatible target? time to verify? resource available? bound tight? invalid config? Masks bắt buộc không bị learned policy override.

**Policy variants:**
- E0: static order, equal/allocation profiles.
- E1: deterministic rule, thresholds được xác định trước phiên đánh giá.
- E2: cost-aware adaptive bandit/ranking, reward dựa validated n gain, time/cost; context features. Không đồng nhất score với calibrated probability.
- E3: learned supervised/survival ranking: estimate probability tăng ≥1 kit trong budget τ, expected Δn/cost, time-to-hit distribution. Dữ liệu từ trace offline các action trên comparable snapshots; label gain sau verify, censor timeout/early stop/selection bias; không biến missing observations thành zero. Mô hình chỉ route, không tự chứng nhận validity.
- E4: optional online adaptation invocation-bounded, reset state giữa test. Nếu cross-test memory/học weight có thể vi phạm fair protocol, giữ disabled đến khi xác nhận. Không tuyên bố self-learning chỉ vì feedback allocation.

Reward phải phản ánh official WA và thời gian. Với một instance, ΔWA=−Δn*A_kit; score kiểu area gain/time là heuristic lựa chọn. Nếu action làm tốt seed layout mà chưa tăng n, có thể đo proxy intermediate nhưng không claim official gain. Exploration budget được kiểm soát; không dùng online regret lý thuyết như đảm bảo nếu reward nonstationary và state thay đổi.

Đối chứng policy: same engines, same available resource; static allocation; best fixed engine; rule; adaptive nonlearned; learned if data đủ. Đánh giá end-to-end heldout. Randomize action order trong exploration matched snapshot; log propensities/nondeterminism. Train/cal/holdout split theo family/instance, không chỉ random pose trong cùng instance.

## 5. Reliability/failover
- Engine failure: mark reason; retain incumbent, switch compatible lane.
- Verifier rejects: quarantine candidate, classify invalid geometry/quota/schema/precision; never commit. If repair available and time permits, new bytes get independent validation.
- Timeout: solver outcome unknown; record elapsed and reason without fabricated infeasibility.
- Memory caps: reduce optional pool/caches or terminate child; parent retains verified best.
- Stale result: re-evaluate immutable snapshot as separate candidate; no blind merge.
- External unavailable/license incompatible: PRODUCT_DISABLED for that adapter, retain design/alternative, not conclusion on algorithm.

Runtime safety and intelligent controller are separate. AI engineering value comes from measured decisions and coordinated algorithms, not requiring LLM-generated answers.
