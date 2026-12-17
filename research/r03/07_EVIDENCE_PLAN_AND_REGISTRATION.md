# 07 — Kế hoạch bằng chứng, thiết kế R0.4 và bàn giao hồ sơ

## 1. Phân biệt nghiên cứu, triển khai và kiểm chứng

R0.3 là vòng khảo sát cơ chế. Không có kết quả build/search mới. Không đánh giá tốc độ thực của AI Coding Agent bằng tốc độ làm tay. Tách tốc độ viết code, khả năng song song hóa, chi phí chạy solver, và thời gian thu bằng chứng. Có thể chia module trên PC theo interface chung và tự động hóa, nhưng so sánh thuật toán vẫn phải cùng thời hạn, CPU và quy trình checker. CI cloud hữu ích cho unit tests, parser, invariants và reproducibility; không chứng minh giá trị end-to-end trên máy thi. 
Từ đây không đặt mỗi weekly estimate cố định. Kế hoạch nghiên cứu lớn dựa vào mục tiêu, dependency và bằng chứng. Gói deliverables trước hạn đăng ký là một nhánh song song, không bắt R0.4/R0.5 tước đi cơ chế tiềm năng. Không ấn định số team members hay cấu hình máy chưa có.

## 2. Câu hỏi R0.4 cần trả lời trước implementation

- Kiến trúc nào dùng chung original geometry/pose, working-state transactions và verifier? Interface nào có exact/candidate-only flags, deadline propagation, warm start?
- X1–X4 là các hệ hoàn chỉnh đủ cạnh tranh hoặc những thành phần có thể nối ở điểm nào? Khi ghép X5, dataflow nào optional, không over-integration?
- Sinh pose contact, pocket, angle refine, pattern nên là cùng pool adapter hay riêng engine? Chứng minh candidate validity, lưu type/cache bằng key nào, xử lý circle analytic?
- Mô hình capacity clique nên làm probe lười, finite oracle, cost feature hay một phần solver chính? Chọn local region size và update revision ra sao? Cần đối chứng tương đương Mosaic (clique) và DB-PBBC (forward checking) trong phạm vi khả thi.
- Controller có action/quota schema, log đủ cost/censor và safety mask để hỗ trợ ranker/bandit/RL sau này không?
- Chốt tên research hypotheses; không chọn một thuật toán là "đóng góp" trước khi có bằng chứng. Phản biện R0.4 bằng counterexample hình học và objective, sau đó gửi Astra ở R0.6.
- Nền tảng lập trình và thư viện dựa trên native build compatibility/architecture, compliance rule, license và phần cứng mục tiêu. Không lựa chọn C++/Rust/Python chỉ vì quen; prototype không quyết định production language.

## 3. PC experimental program (mới là thiết kế; NOT_RUN)

### G0 — Chuẩn hóa hợp đồng, dữ liệu và môi trường
Xác nhận backend có được phép sử dụng trọn solver không, official checker, resource limits, OS/threads/runtime accounting. Lấy dataset train đúng bản; inventory toàn bộ 1.000 theo README/official count sau xác minh file thực, không bịa phân bố. Kiểm trùng/mối liên hệ theo geometric canonicalization cho chia family (offline chỉ cho partition, không dispatch nghiệm). Thống kê Q, m, vertex count, circle prevalence, aspect ratio, concavity, symmetry, area upper bound, shape scales, target sizes. Định nghĩa stratification và seed trước chạy; 12 pilot đã nhìn là development, không cho vào heldout độc lập.

### G1 — Correctness contract
Unit tests, property tests và checker parity: polygon/convex/concave/circle, contain-other, near tangent, self-intersect invalid input nếu hợp đồng quy định, rotated polygon + no mirror, gap±ε, tường chạm, large coordinate, small/skinny polygon, transform round-trip, finite doubles, duplicate/malformed/unknown piece_id, set IDs, quota trim. Xác nhận mọi accelerator giữ soundness với original g; benchmark exact and approx flags. Test offset biên S với actual pinned dependency và đúng version; F mode/gap/circles. Watchdog/cancel và timeout failure injection, failed validation giữ incumbent và serialize trước deadline.

### G2 — Strong baseline identification
D0 safety; D1 contact + diverse order; S corrected Sparrow; F native direct/global/local/periodic relevant modes nếu allowed; F partial knapsack vs exact target adapter; graph finite builder nếu khả thi. Đối chứng thực theo full compute, không chia thêm CPU cho treatment. Có thể screen ở 15/30 s và kiểm trajectory đến 120 s trên dev families, không coi cutoff sớm đủ cho kết luận cuối. Một solver xếp ít nhưng thời gian cực ngắn không tự hơn vì WA primary. Tính mọi overhead.
 
### G3 — Cơ chế theo matched snapshots
Cố định instance, target, snapshot origin, available time, candidate source; nếu action sửa F thì record geometry retained và released quota. So:
- generator contact vs angle refinement vs field; same placement selector và cost;
- motif none/pair/mixed/native periodic cùng budget;
- per-type count vs clique partition/flow vs direct forward checking vs local exact;
- single/joint release và reinsert vs comparable random/pocket neighborhood, continued native/global/restart/build-from-b;
- static schedule vs capacity-informed rule vs learned ranker có cùng candidate/action pool.
Lấy snapshots có và không có gần khả thi (không chọn winner 017), đo prevalence, opportunity, response latency, success conditioned and overall. Counterfactual true run: seed/engine state tương đương; nếu không resume được, ghi warm-start cost. No timeout/invalid exclusions. Hậu kiểm causal: effect giữa treatment/control cùng budget, denominator ổn định, condition selection không lấy nhãn b cuối.

### G4 — Kiểm tương tác và full system
Factorial (thực nghiệm nhân tố) targeted: A candidate source (baseline/enhanced) × C capacity signal (off/on), sau đó B motif (off/on) × C use in construction/repair (none/both hoặc từng phase), E adaptive versus static. Không cần full 2^6 nếu các factor không tương thích; thiết kế cặp hoặc blocks xác định trước. Mục đích không chỉ xác định module gain mà xem gain còn giữ khi tích hợp.
Compare X1–X5 at equal wall including input/preprocess, identical CPU/RAM allowance, identical output validation. Mọi cấu hình chọn dev trước heldout. Tập 50–100 instances family-heldout × 3 seeds là một phương án xác nhận đề xuất, không target cứng dựa trên dự đoán tốc độ. Đội có thể chạy parallel across instances trên nhiều tài nguyên nếu điều kiện phép đo không bị cạnh tranh; dùng wall/cpu per worker, tránh thermal/memory oversubscription. Chọn size/seed grid trước xem score, tăng thêm bằng chứng nếu effect chưa rõ.

### Các metric chính và phụ
Primary: valid output / WA summed mm² and paired ΔWA, count kits (report per case), runtime tie rule. Invalid test theo checker authoritative; cho đến khi rõ ambiguity invalid-drop-set vs invalid-all, thiết kế fail-closed. Count wins/ties/losses; report tổng và nhóm, per-seed. 
Anytime: b(t) certified, time-to-first/best, gaps to **certified** global upper bound; area bound chỉ là UB, không gọi là optimum thật. 
Mechanism: preprocessing, geometry calls, pool availability, clique partition construction/time, F_max deficit, false-negative diagnostic, reinsertion success, eligible calls, true gain/action cost, acceptance. 
Costs: wall, cpu, cores/thread, peak RSS, startup/serialize, artifacts, model size/inference. Learning diagnostics: heldout calibration, censor, uncertainty. 
Show paired distributions and family-wise effect; report confidence intervals via paired bootstrap family-level if appropriate, no claim statistical significance without plan. Distinguish runtime reliability and mean effect; no success by selecting a fortunate seed. 
Stop conditions: no performance claim from a unit test; no claims from screening; no hard rejection solely from early noisy small samples. A phase that shows no signal may still identify confound or new question. Fix bugs and compare again with clean controls.

### Trace record prototype schema (thiết kế, không hiện thực)
run_id, input_family, file provenance, commit/version, machine_id, cpu/threads/limits, rng_seed.
state_id,parent_state_id,revision,elapsed,remaining,cert_b,target,counts,c_valid_or_tentative,d,source/engine,geometry_policy.
action_id,state_id,action,pool_id,capability,params,time_cap,start,end,cpu,stop_reason; motif_count; pose_count; n_blockers; released_types; clique_count; flow; deficit; candidates checked/rejected, verification/error, new_cert_b.
candidate_id,type_id,pose,source,exact_wall,exact_conflict_witness,revision.
result_id,serialized_hash,verdict,accepted_sets,WA,elapsed,validator_version,checker_version (unknown until received). 
Không dùng hash/ID làm prediction feature hay precomputed test lookup. Log entry time contemporaneous, không gán state b bằng final b.

## 4. Nhánh chuẩn bị S1 song song (chưa nộp)

Hồ sơ đề xuất phải dựa đúng template BTC, người dùng chưa cung cấp thông tin cá nhân/đội. Không tự điền A1 tên đội, A3/A5 thông tin người. Chưa xác nhận có phải nộp thêm sản phẩm/repo trong vòng đăng ký; không đoán. Các tài liệu official riêng, không đưa tệp gốc vào public repo.

Gợi ý title để đội duyệt (không phải tên đã chốt): 
- VI: AdaGraph-Nest: Hệ thống tối ưu bố trí chi tiết rập theo bộ sản phẩm hoàn chỉnh với cơ chế tìm kiếm hình học thích ứng.
- EN: AdaGraph-Nest: Adaptive Geometric Search for Complete-Kit Irregular Nesting.

| Phần S1 đã đối chiếu | Nguồn nội dung chuẩn bị |
|---|---|
| B1 Tổng quan nghiên cứu | 01 & 08, R0.1/R0.2; quan hệ paper trong/ngoài nước; tìm nguồn trong nước thực sự phù hợp trước viết, không invent |
| B2 Ý tưởng, cấp thiết, tính mới | quota-driven construction/repair, graph capacity and decision hypothesis; không nói "đầu tiên" |
| B3 Kết quả sơ khởi | P0/P1 verified historical, giới hạn 12 train/unmatched time/no checker, 017 example không claim thắng |
| B4 Tài liệu tham khảo | source register, ưu tiên bản bài trực tiếp; abstract-only gắn loại tài liệu, không claim chi tiết không đọc |
| B5 Mục tiêu, nội dung và phương pháp | X1–X5 và G0–G4; user dự tính dùng AI coding hỗ trợ phát triển, tách runtime offline |
| B6 Sản phẩm | solver offline đúng schema, checker nội bộ, visualizer, nguồn và báo cáo thử nghiệm; chỉ ghi mục tiêu chưa hoàn thành |

Các mốc dự kiến theo thể lệ đã xem: đăng ký trước 23:59 20/12/2026; sơ loại 21/12; chung kết 26–27/12. Phân biệt mốc nộp với nhịp nghiên cứu. Không tự thay ngày nếu BTC cập nhật; kiểm lại lúc nộp. Không đặt scope theo tốc độ truyền thống. Tổ chức workstream chuẩn bị hồ sơ song song để không đóng băng R0.3/R0.4.

Cần hỏi BTC về deliverables S1/vòng sơ loại; dùng full external solver/OSS, mã đã có và phần mới sau mở đề, khai AI; cách lấy checker/chính sách invalid; CPU/wall, I/O/dependency packaging. Điều lệ có yêu cầu công khai trước mở chung kết với mã có sẵn và phần có sẵn không tính vào điểm mới kỹ thuật. Không suy rằng mọi nghiên cứu thiết kế trước bị cấm; xác nhận cách khai báo. Không hứa xếp hạng cuộc thi.

## 5. Checklist quyết định sau R0.3
- Đã thu hẹp claim sai bằng prior art nhưng không thu hẹp không gian nghiên cứu.
- Đã có cơ chế kết hợp và adverse cases cho sáu trục; còn cần full-text near works (GeoNest, PoT, EURO abstract full nếu xuất bản), nguồn Việt Nam và xác nhận BTC.
- R0.4 sẽ thiết kế sâu các phương án và contract hợp nhất; R0.5 thiết kế algorithm/data structure/experiment đủ để triển khai trên PC; R0.6 Astra độc lập phản biện.
- Không có solver code, benchmark, checker official run, hay nộp hồ sơ mới trong R0.3. Báo cáo chỉ là bản nghiên cứu đề xuất.
