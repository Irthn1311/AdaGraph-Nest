# 05 — Trục E: Adaptive Intelligence (trí tuệ thích ứng) và quyết định có ngân sách

## E1. Phân biệt ba cấp độ học thích ứng

1. Per-instance selection (chọn theo instance): từ hình học, quota, complexity ban đầu, chọn engine/config. Không cần model lớn, không dùng ID instance để tra nghiệm.
2. Online adaptation (thích ứng trong run): tùy search state và tín hiệu đã quan sát, chọn hành động, severity và horizon. Có thể dùng rule/ALNS/bandit, cập nhật thống kê; không phải tự huấn luyện LLM.
3. Offline learning (học ngoại tuyến): học từ traces train để dự đoán hành động/chi phí/gain; test family-heldout. Weight model cố định khi thi, chỉ cập nhật thống kê hợp lệ trong run nếu cần. Không có inference cloud, không tải model lúc chạy.

[S20] Reijnen et al. ICAPS 2024 dùng MDP để điều khiển destroy/repair, mức phá và acceptance trong ALNS (minh họa bằng Orienteering stochastic). Đây là tiền lệ trực tiếp cho "AI điều phối heuristic", không chứng minh RL hiệu quả cho Nesting. [S25] Domović et al. 2019 đã dùng evolutionary hyper-heuristic cho marker making, mã hóa sequence, rotation, placement rule và grid setting. [S27] GeoNest trực tiếp học chọn neighborhood theo graph; chỉ abstract verified. [S21] Schede & Tierney 2026 khảo sát portfolio cấu hình theo cutoff và time-quality trajectories. [S30] Run2Survive sử dụng survival analysis cho runtime censored của algorithm selection; chuyển sang time-to-next-kit cần xử lý event khác và policy censoring. [S31] DaCosta et al. dynamic bandit có change detection. Không nhận controller, model con hay multi-agent là đóng góp mới tự thân.

## E2. Mô hình bài toán quyết định

State s_t = (instance descriptors, working layout revision, certified b, target k, d_i, candidate features, constraints, search engine state, elapsed, budget left, action history). Chỉ dùng dữ liệu có tại thời điểm t. Các features từ candidate flow/graph là optional, mọi backend có subset tối thiểu. 
Action a = (operator, parameters, horizon τ, input state, resource cap) với eligibility mask xác định bởi capability, deadline và luật. Actions có thể là build_from_b, target refinement, generate extra candidates, local direct, shallow single repair, joint neighborhood, restart, compaction, pattern exploration. Kết quả kiểu FULL_CERTIFIED, PARTIAL_VALID, WORKING_COLLIDING, OVERSIZE, UNKNOWN_CUTOFF, ERROR. Không gọi action "fail infeasible" trừ chứng minh đúng phạm vi.
Transition có thời lượng ngẫu nhiên; đây gần semi-Markov decision process (tiến trình quyết định bán Markov) vì một action mất vài ms hoặc nhiều giây. Không coi mỗi iteration là chi phí giống nhau. Reward chính:

    R(s,a,s') = b_cert(s') - b_cert(s) ≥ 0

nếu luôn giữ monotonic incumbent. Theo một instance, quy đổi WA improvement = A_kit * R. Giữa instance, cân nhắc utility chính là delta WA tuyệt đối theo quy định tie; nếu tối ưu set count trung bình có thể khác tổng WA. Working state reward proxy (deficit reduction, overlap, reinsertability) ghi riêng, không gọi là certified gain. Nếu action không tăng b tức thời vẫn mở đường cho chuỗi action; cần episode reward hoặc phân bổ credit, không luôn kết luận action vô ích.

Đồng hồ tuyệt đối deadline=120 s theo đề. Reserve verifier/export đo thực tế. Mọi action khai báo startup, expected/p95 cost, khả năng ngắt, bộ nhớ/threads. Không gọi action không có cutoff trong khoảng còn lại. Tránh chia time thành phần cố định theo cảm tính; có baseline schedule trước.

## E3. Decision Score: xác suất đúng nghĩa và chi phí

Khi k=b+1, sự kiện T_a là thời gian đến khi action/episode tạo bộ tiếp theo được chứng nhận. Đặt:

    P_a(s,τ) = Pr(T_a ≤ τ | s, a)
    G_a(s,τ) = E[Δb_cert within τ | s,a]
    C_a(s,τ) = E[wall time consumed including start, search and verify].

Nếu action chỉ nhằm k=b+1, G=P nếu Δb chỉ nhận 0 hoặc 1 và cả hai đại lượng dùng cùng horizon. Nếu có khả năng nhảy b+2, phải model expected gain riêng. Có thể xếp hạng theo A_kit * G_a / C_a với penalty rủi ro lớn (deadline/memory) và eligibility. Đây là heuristic myopic; không bảo đảm tối đa b tại T vì state change và multistep credit. Không chọn action chiếm toàn τ nếu action nhanh có thể tiếp tục; mô hình dự đoán duration phân biệt terminal/censor.

Baseline 1 — fixed policy: script time-budget and target, có no-op/continue và restart.
Baseline 2 — deterministic state rule: dùng raw near-feasible, count bottleneck, progress slope, time left. Không gọi là xác suất nếu score chưa hiệu chuẩn.
Baseline 3 — empirical ALNS: per operator weights / recent gains, same resource. Ví dụ EWMA r_{t+1}=(1−α)r_t+α * reward_per_episode, biến thời lượng phải log. So credit binary certified vs shaped proxy và chi phí.
Candidate 4 — contextual ranker/cost model: gradient-boosted trees/logistic/survival simple trên state features. Học khả năng gain trong horizon đặt trước, chi phí, censor. Không cần LLM hoặc GNN ban đầu.
Candidate 5 — graph encoder + RL: chỉ nếu đồ thị mang thông tin gia tăng trên same state and candidates; so MLP/linear/rules, exact same action pool. DRL joint tune có thể học destroy severity/horizon/acceptance, song dữ liệu và generalization chi phí hơn. Không cắt scope theo deadline đăng ký; giữ làm phương án nghiên cứu.

## E4. Censored log và data quality

Một episode cutoff ở τ không biết T_a thật (>τ nếu quá trình chưa tạo nghiệm và có thể tiếp tục). Đó là right-censoring (kiểm duyệt phải) đối với time-to-event; nếu terminated do error, invalid or policy stop, cần reason riêng, không mặc định independent censoring. Với task cố định "có gain trước τ hay không", episode chạy đủ τ và không gain là label 0 cho horizon đó, nhưng không là bằng chứng action vĩnh viễn vô ích. Nếu không chạy action đến τ vì policy khác chọn, phản thực bị thiếu.

Offline log có action bias: state mà rule chọn repair khác state mà rule chọn restart. So observed per-action reward không xác định causal advantage. Thu matched snapshots, randomize action selection trong dev cap, log decision probabilities/capability and horizons; snapshot phải có warm state tương đương. Không dùng hindsight cuối b, hidden test results, file names hoặc hash làm feature. Chia heldout theo family, chỉ tune trên dev; freeze model/config trước heldout. Event và cost prediction báo calibration curve, Brier score (điểm bình phương sai lệch cho xác suất), loss theo horizon; với censor dùng phương pháp phù hợp, không gán imputed T=τ rồi hồi quy thẳng. Evaluator end-to-end vẫn là WA/validity/runtime, không phải AUC.

## E5. Khi nào cần nhiều model hoặc Agents?

Kiến trúc đề xuất có decision module (mô-đun quyết định) logic duy nhất với optional predictors: gains, cost, compatibility/reinsertability. Các predictor có thể là chung một model đa đầu hoặc nhiều model nhẹ; không giả định số model con. Outputs phải cùng schema, gắn state_revision và deadline. Nếu gain cao nhưng cost predictor dự báo quá hạn, eligibility không cho action chạy. Nếu models mâu thuẫn, rule safety, uncertainty, observe/explore bounded; never override verifier. 
Agentic search có thể hiểu là loop Observe → Decide → Act → Verify → Update; không nhất thiết dùng nhiều LLM agents. Model dự báo không trực tiếp đặt các đỉnh polygon. LLM/Coding Agent là công cụ phát triển offline, khác runtime solver. Trong vòng thi, mạng bị cấm khi solver chạy; AI development phải khai báo. Học online cần tách làm thay đổi thống kê trong một instance vs lưu học hậu nghiệm test sang instance khác; latter phải xác nhận luật và protocol trước dùng, không lưu nghiệm hay identity.

## E6. Tiêu chí nghiên cứu E
- Static portfolio phải có total time và CPU như controller. Benchmark best single engine ở toàn hạn; không dùng oracle biết trước ca nào thắng để chứng minh router.
- A/B trên cùng candidate pool/state cho rule, weights, ranker; tách hiệu ứng do thêm candidate generator, graph creation hoặc extra compute; calibration và held-out end-to-end.
- So continued search/resume thật với restart warm-start layout; log overhead; so action cost quantiles.
- Reward chỉ cải thiện proxy mà không tăng certified b trong full experiment: không đủ. Nếu rule và learned tie, giữ rule cho product; tiếp tục tìm model feature/label khác nếu có luận điểm, không phủ định adaptive research.
- Nếu cutoff hit, output incumbent đã verify; không để selector có quyền bỏ nó. Mục tiêu dùng decision intelligently, không "AI tự học" như claim marketing.
