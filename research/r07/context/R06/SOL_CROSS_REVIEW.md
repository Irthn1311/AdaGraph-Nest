# AdaGraph-Nest — R0.6 Sol cross-review & R0.7 decision
**Ngày:** 17/12/2026 (Việt Nam)  
**Trạng thái:** Đề nghị chấp nhận có điều kiện R0.6, chuyển sang R0.7 — Contract Repair & Integration Blueprint. Chưa chọn cấu hình nộp, chưa sửa code solver, chưa chạy benchmark mới, chưa nộp hồ sơ.  
**Phạm vi:** phản biện độc lập sau khi nhận `ASTRA_R06_REVIEW_FOR_SOL.zip`, không thay kết quả thực nghiệm bằng sự đồng thuận giữa các AI.

## 1. Nguyên tắc và quyết định

Kế thừa sáu nguyên tắc của người dùng: bác giả thuyết không bác hướng; tính mới không nhất thiết ở mọi thành phần; tận dụng đối chứng mạnh; định kỳ quay lại thiết kế ban đầu; tách khám phá/kiểm chứng/công bố; không cứu bằng mọi giá, không bỏ thiếu bằng chứng. Không lấy hạn đăng ký hoặc tốc độ triển khai thông thường làm căn cứ tự ý cắt scope. Đăng ký là nhánh công việc song song; kiểm tra thể lệ và quyền dùng thành phần trước khi phát hành.

**Kết luận:** X5 vẫn là kiến trúc mở, không phải pipeline bắt tất cả engine. Sửa hợp đồng hình học, bằng chứng có phạm vi, quản lý ngân sách và chuyển giao bố trí, rồi đấu công bằng các engine. Phân biệt giá trị thuật toán, giá trị phần mềm/hệ thống và giá trị thi đấu. Không đặt graph/AI học chính sách là mặc định bắt buộc, nhưng giữ chúng như cơ chế có câu hỏi nghiên cứu rõ. D6 là họ solver độc lập, chứ không bị ép thành sửa hậu kỳ. D1 cần thử sớm ở construction.

## 2. Audit gói và bằng chứng

### 2.1. Nguồn và tính độc lập

ZIP đọc được, CRC hợp lệ; 7 file theo SHA256SUMS đều khớp. A: lập trường chỉ có context trung lập. B: đã thấy thiết kế và dữ liệu P0/P1. C: đối chiếu lịch sử, đính chính A/B. C có hiệu lực khi mâu thuẫn; không coi A/B/C là ba thí nghiệm độc lập. B có 45 dòng (3 BLOCKER, 27 HIGH, 14 MEDIUM, 1 LOW); không phải 45 lỗi đã xảy ra. C có 33 quyết định và 10 nhóm sửa đặc tả/nghiên cứu. C tự sửa B-044 (X5 không bắt mọi engine), B-038/039 (không có bằng chứng incumbent tụt trong thiết kế cha tuần tự), B-042/043 (E2–E4 nghiên cứu có điều kiện), hạ mức nguồn GeoNest xuống thứ cấp. Chưa chứng thực độc lập toàn văn mọi paper trong source register; không đưa nhận định về API hoặc quyền dự thi hiện hành thành sự thật đã xác nhận.

### 2.2. Audit dữ liệu độc lập thực hiện bởi Sol

Đọc trực tiếp 12 blob GitHub `miqua2308/ITHackathon/train/set_*.json` theo SHA trong manifest nguồn P0. Tính Git blob hash SHA1 theo b"blob "+byte_length+NUL+raw: 12/12 khớp SHA. Đọc JSON với Decimal cho cả số nguyên/thực, so cấu trúc với P0 local: 12/12 nội dung bằng nhau, 0/12 byte giống nhau (serialization khác). Điều này xác nhận dataset theo giá trị, **không** tái tạo binary/runtime, lịch CPU hoặc chứng minh executable thực tế từng đọc đúng các byte đó.

| Test | Git blob SHA đã xác minh |
|---|---|
| 000 | c86f25e368720a748bbf24e8677b822c5611d304 |
| 001 | c3c2e9de6fb9b4cb3d5f35d214af45100ccf50b5 |
| 002 | bfa89eed609139da612254943fa7b236be9b09ab |
| 017 | a0dd455d006e70cb9d70627821b37ed7bdfe51cd |
| 083 | 434cd1b544dd181ed2419cf3303aad365fc6f98d |
| 154 | 74af2ef66759a70fdf52f934254dd7e4ff11b350 |
| 250 | 85d077d76273196f1538ad4b6bbb442b37a617fa |
| 399 | 1a70790514f66bec4abd60b83876aac305f3cd11 |
| 512 | 238e6cc4e105a36a861550f22dae7c5387a4f52d |
| 645 | 7d1299a4bf56579c738789dc2c40aeb5418d74ef |
| 800 | e60c855e69846d2fecc68ad4c090faf85284062d |
| 999 | beeabf5c60cd5b5ac5f6e90074bab01fa4e5751c |

### 2.3. Tổng hợp độc lập pilot 12 test

Từ `AdaGraph-Nest-P1/p1_metrics.csv`: Greedy P0 trước portfolio = 184 theo lịch sử; không có tái chạy. P0 portfolio = 193; B1 = 208; H = 208; G = 209; E = 209.

| Cấu hình lịch sử | Số bộ | WA tổng (m²; thấp tốt hơn) |
|---|---:|---:|
| P0 portfolio | 193 | 35.92014533 |
| B1 portfolio + strip | 208 | 30.36973732 |
| H harvest | 208 | bằng B1 vì số bộ mỗi test không cải thiện |
| G graph-style repair | 209 | 29.85106071 |
| E extra strip retry | 209 | 30.08932556 |

G−E = −0.23826485 m²; thắng/hòa/thua 1/10/1. Bỏ 017, G−E = +0.28041177 m². Lợi thế phụ thuộc ca nhỏ, không phải bằng chứng về ưu thế học/điều phối. G và E không matched budget: G bao gồm harvest (không cộng lại), B1/P0 thời gian là các bước khác, 10/12 G > nominal 4s của subprocess E, E có 5 lỗi/timeout và giữ B1; nominal không phải end-to-end deadline. P1 chưa thực hiện clique, flow, SCC, D5, learned policy. Không tự đổi tên Direct insertion P1 thành fixed-sheet D2. Báo cáo cũ kể probe 017 seed 555/3s ~5997.49; raw lưu seed 555/2s >6000, seed 559/3s timeout. Chưa có hiện vật chứng minh probe kể lại, không tính vào kết quả, không kết luận nó chưa từng xảy ra.

017: window giữ 372/377, đủ 11 bộ, incumbent B1 12, target 13; joint và single đều đạt 13, cùng giữ 371/372 vị trí cửa sổ và bỏ vị trí piece9. Single cho phép đến hai blockers/lượt, nên không suy đã chứng minh one-blocker search hoặc joint cần thiết. Direct-insert đã chèn 3 còn thiếu 2 trước khi dừng. 399 ít deficit hơn 017 nhưng thất bại; 083 giảm thiếu chưa hoàn chỉnh. Chưa đủ dữ liệu ước lượng policy.

### 2.4. Kiểm lại nhân chứng vượt khổ

Đối chiếu 47 lượt với attempts/meta/raw. Với 34 lượt đã log full-invalid, Sol đọc lại trực tiếp hai đỉnh được nêu trong CSV C bằng Decimal; kiểm bình phương khoảng cách > (6000+2epsilon)^2+(1500+2epsilon)^2, epsilon=1e-6. 34/34 witness đúng, dư nhỏ nhất 11.6396883 mm ở 399/raw_02. Cặp được chọn là witness chứ không nhất thiết diameter cực đại. Mọi dịch/xoay cứng chung giữ nguyên khoảng cách; 34 bố trí đã lưu không thể fit nguyên khối. Không chứng minh target k vô nghiệm hoặc giải lại/cắt/di chuyển tương đối không hiệu quả. Với nhiều cặp không chung piece, matching cardinality là cận dưới số vị trí phải rời khối cứng; cặp chung một mảnh không được cộng hai lần. Thử như prefilter rẻ so với quét cửa sổ; không dựng graph mọi cặp mặc định. Đây không phải cận số blockers sau crop.

Ba mốc:
- b_j: best ngay trước raw attempt j; reconstructed tuần tự từ P0/B1.
- b_H: B1 lúc bắt đầu harvest.
- b_C: best có chứng nhận tại thời điểm commit thật; phải log trên hệ song song.

| k−b_j | k=b_H | k=b_H+1 | k=b_H+2 | Tổng |
|---|---:|---:|---:|---:|
| 1 | 2 | 24 | 0 | 26 |
| 2 | 0 | 4 | 0 | 4 |
| 3 | 0 | 2 | 1 | 3 |
| 7 | 0 | 0 | 1 | 1 |
| Tổng | 2 | 30 | 2 | 34 |

2/26 khi phân loại theo b_j, 2/30 theo b_H; cùng raw_02 của 017/399 từng vào fill. Chỉ là retrospect selection, không xác suất thành công online. 19/22 fill từ dải đủ b_H, 36.212498/40.725508s = 88.9185% riêng fill, không phải tiết kiệm hệ thống. Tách mở rộng một bộ từ trạng thái b và rescue gần đủ k. Log lý do từng lần mất ứng viên; không quy mọi dải bỏ cho một filter.

## 3. Sửa bắt buộc R0.7: correctness contracts

### 3.1. Mục tiêu, cận, và hình học

Mỗi input max k tương đương min WA = LW−k*A_kit. Tổng nhiều test là tổng WA từng test, không thể thay bằng tổng k. Hòa dưới 0.01 mm² theo văn bản không bắc cầu (0,.006,.012); cất số thô, không dùng fuzzy comparator để sort. Chính sách lỗi/thời gian, schema set_id, tie xác nhận BTC; report riêng invalid và timeout, không che trong aggregate. K(F)=min floor(c_i/q_i) chỉ khi hình học feasible; d=0 không chứng minh feasible. Monotonicity F(k) suy F(k−1) bằng xóa; heuristic failure không suy infeasible.

Khôi phục cận chu vi bao lồi của R0.3, bị giảm độ mạnh trong R0.5. Với một hình compact liên thông đơn (polygon/đĩa), diện tích thật a, chu vi convex hull p, bán kính r>0:

    area(S ⊕ D_r) ≥ a + r*p + πr²

Lập luận: các lớp nở giữ liên thông, chu vi ngoài a.e. không nhỏ hơn chu vi bao lồi; convex hull(S⊕D_t)=conv(S)⊕D_t, chu vi tăng 2πt; coarea tích phân. Không dùng diện tích hull thay a; không áp cho tập nhiều mảnh rời. Với 0<r<(g−eps)/2, hình nở của các chi tiết hợp lệ tách nhau. Tử U_area_offset = (L+2eps)(W+2eps)+2r(L+W+4eps)+πr²; mẫu = sum_i q_i(a_i+r*p_i+πr²). Chặn trên tử, chặn dưới mẫu, chia làm tròn hướng ra ngoài rồi floor; nếu không chắc quay về area bound hoặc unknown. Cận hull perimeter không yếu hơn cận Brunn–Minkowski ở đây. Sol tự tính monotone-chain trên 12 input, dùng shoelace Decimal và float perimeter để mô tả, r sát dưới nửa gap: 001 28→27, 002 32→31, 250 42→41, 645 30→29, còn lại giữ. Tổng cận 282→278; không ca nào đạt cận lịch sử, không khẳng định tăng tốc. Cần số học chứng nhận để dừng tối ưu. Không chọn r vượt policy tolerance. Per-type impossibility phải xét giao hai điều kiện chiều ở cùng góc.

Miền cấm của placement khi khe g_s>0:
    forbidden = {t: dist(Q,A+t)<g_s}
              = Q ⊕ (−A) ⊕ open_disk(g_s)
Không thay bằng interior của closed dilation. Phản ví dụ rãnh chữ U rộng 4, đĩa bán kính 1, khe yêu cầu 1: trục giữa đạt equality với hai thành, các dịch ngang nhỏ vi phạm; trong phần rãnh đủ sâu, trục giữa có thể thuộc interior offset đóng nhưng hợp lệ. R0.5 chưa đúng ở chỗ này; đây là lỗi đặc tả của Sol. Contact tại isolated point/line phải được bảo toàn. Broad-phase hoặc xấp xỉ NFP chỉ proxy nếu chưa chứng nhận. Cận ô góc với shortest angular distance h∈[0,π], H=sqrt(hx²+hy²)+2*rho*sin(h/2), làm tròn lên; trừ/cộng H với khoảng cách interval để pass/fail/unknown đúng phạm vi. Dùng contour hình gốc (circle analytic), không chứng nhận proxy. Reflection cấm ở generation; residual không phải chứng minh phân biệt phản xạ tuyệt đối nếu hình gần suy biến trong tolerance.

### 3.2. Independent Validator (bộ kiểm độc lập)

Không dùng nguyên checker prototype P0/P1 làm cổng xuất: giữ toán hữu ích, viết contract mới. Strict schema: JSON không duplicate key, các trường số finite không bool, ID/set integer/đúng miền, không thiếu/dư copy; fit rigid geometry gốc, đúng correspondence, gap solid (containment cũng collision), wall, đủ quota. Tách search policy có slack khỏi checker policy; không mặc định tăng clearance và lấy mất các exact-fit solution. Với hình tròn không dùng approximation làm chứng nhận. Serialize rồi verify đúng bytes, digest immutable; một parent sở hữu verified result; chỉ emit bytes đã verify. Official checker parity còn yêu cầu fixture/PC và văn bản BTC; không khẳng định đã khớp.

### 3.3. Deadline supervisor (giám sát hạn chót)

R0.5 SOLVE while can_allocate_and_finish có nguy cơ dừng nhận còn kết quả kiểm được khi không đủ thời gian dispatch thêm. Tách 3 cửa sổ:
- dispatch_open: budget cho việc mới và tài nguyên;
- receive_and_verify: tiếp tục nhận/kiểm pending khi còn đủ thời gian, giới hạn bytes/count để tránh ngập; đặt subdeadline, cancellation;
- finalize: chặn commit quá sát hạn, kill/reap child đúng chính sách, emit verified bytes, flush, exit.
Reserve phụ thuộc kích thước output lớn nhất đang có/được phép nhận, chi phí verifier và I/O. Worker giải phóng CPU/RAM reservation khi thực sự dừng. Sau verify so best.n tại chính commit trong single writer; stale full snapshot độc lập vẫn hữu ích; delta phải đúng parent hoặc reconstruct. Cập nhật b_C, không overwrite n cao. R0.5 có check monotonic sẵn; đây là clarification/risk prevention, không báo race đã xảy ra. Deadline từ lúc process invocation, gồm startup, parse, library load, generation, IPC, verify, serialize, output, cleanup; p99 không chứng minh worst-case. Hành vi runner/OS cần thử, không cấp thêm 120s cho mỗi engine.

### 3.4. Graph certificates & finite search (chứng nhận đồ thị và miền hữu hạn)

Mỗi certificate khóa problem digest, canonical geometry policy/gap/wall, F geometry/pose digest, P digest, k, d, partition, branch/constraints và provenance liên quan. Direct pool tương thích F cố định khác pool có blockers. Clique là pairwise conflict đã chứng minh, không đồng nhất connected component; partition rời. Flow nguồn→type capacity d_i, type→clique capacity 1, clique→sink 1. Cut cap<D đủ bác relaxation không cần maxflow hoàn tất. Partial flow<D không đủ. Saturating flow D chỉ necessary; còn conflict giữa clique. SCC hỗ trợ: sau integral flow D, cung type→clique chưa dùng supported iff có đường clique→type trong full residual graph (bao gồm sink); used supported. Cho thêm cycle, hiệu hai flow là circulation. Chi phí O(V+E) cho SCC sau flow, cộng dựng clique/flow; so với brute force ép từng cung, direct MRV. Chỉ bỏ trong đúng relaxation đó; không xóa pose toàn cục. D5 dùng tri-state SAT (kiểm candidate), UNSAT (chứng minh cả hai nhánh), UNKNOWN (timeout/thiếu proof); SAT bất kỳ nhánh -> SAT, UNSAT+UNKNOWN -> UNKNOWN. Unknown edges có thể bỏ để relax (UNSAT relaxation có giá trị), bỏ unknown poses thu hẹp miền (UNSAT chỉ cho miền nhỏ). Pool mở rộng P_old→P_new là identity mới. Sửa trace R0.5 khi flow fail rồi D5 success, ghi rõ đổi pool/branch. Graph không tự chứng minh miền liên tục đã tìm hết.

## 4. Mở rộng nghiên cứu có giá trị: không phải thu hẹp scope

### 4.1. Cross-target state reuse (tái sử dụng trạng thái khi đổi số bộ mục tiêu)
Điểm có đòn bẩy lớn nhất theo Sol: tối ưu từ b tới b+1 không nhất thiết restart, nhưng không được yêu cầu mọi solver chia sẻ internal state. Cho D2/D3/D6 cùng nhận/đề xuất bố trí canonical có provenance. D3 nối motif đủ đúng một bộ ở vùng bên phải, cách mọi mảnh ≥g_s, cùng height/policy/frame/quantities, tăng strip length kể cả margin; verify initial full solution trước nhập, rồi compress down. Nếu không có one-kit motif vừa chiều, thử direct/alternative. Đừng giả sử partial, locked, warm/full initial, true checkpoint/resume, intermediate output là cùng capability. Bảng phiên bản phải đo thực tế. D2 reuse từ partial/complete nếu API thật hỗ trợ; D6 xây cơ chế retain/move nội bộ. So cold target, same-target continuation, augmented target, direct schedule/jump và alternative, cùng total budget và trả phí prep. Đích b_C mới có thể đổi khi nhận đề xuất; không dùng hindsight b_H làm feature trước lúc biết. Có thể lưu nhiều topology cùng b, thậm chí thấp hơn b ít nhưng near-complete k.

D3 strip adapter: measure wall margin mu riêng từng phía theo phiên bản; height H'=W+mu_lower+mu_upper−2delta_w, shift=delta_w−mu_lower (trục tương ứng); kiểm đúng trục/dimension conventions. Không mặc định mu=s/2 hay s; có nhánh exact gap 1, delta_w=0 với số học robust, không khai thác tolerance. D2 không coi heuristic feasibility là complete oracle. D6 dùng các phần lồi, cùng translation cho mọi phần của một piece, support inequalities chỉ sufficient với normals cố định, kiểm cặp mới, không suy vô nghiệm toàn cục từ normals/angles đã chọn. D6 full-sheet kq_i, không chỉ repair.

### 4.2. Joint keep-or-replace (giữ hoặc thay vị trí đồng thời)
Khôi phục R0.3 simultaneous old/new. Chọn clean fixed core Fc; O optional old canonical poses, V=O ∪ new poses tương thích Fc, unify pose trùng chính xác theo loại/geometry/provenance, không approximate merge trong proof. Binary x_v:
    c_i(Fc)+sum_{v∈V_i} x_v = k*q_i
    x_v+x_w ≤ 1  for certified conflict pair
    sum_{v∈O}(1−x_v) ≤ r
Tối thiểu r tại k cố định. r là số vị trí cũ không còn ở cuối (kể cả xóa dư nếu không quy ước khác trước), không số thao tác hoặc số admissions. UIDs không ép bản sao cùng loại giả tạo; exact representation vs geometric equivalence ghi rõ. Unknown conflicts có thể lazy validate/cut. Cận từ matching witness chỉ dùng khi cố định rigid-block rescue, không dùng như lower bound chung cho solver mới. Thử shallow 0/1/n blockers độc lập số nhập; D5 finite simultaneous không bắt chạy flow trước; so MRV, D6, repair không graph, graph construction × repair. D1 motifs mềm, lattice/rule-choice/key/orientation riêng, không khóa pattern cứng hoặc đợi D4 thất bại. D0 vector contact baseline khác P0 AABB.

### 4.3. Adaptive Intelligence (trí tuệ thích nghi)
E0 standalone/tĩnh, E1 rule, E2 contextual bandit, E3 learned scorer cần dữ liệu, E4 online controlled reset per-instance; không ép GNN/gọi LLM runtime. Không đóng nhãn PRODUCT_DISABLED chỉ vì chưa có benchmark. Mask theo capability/cost/available budget; log probability chọn (nếu stochastic), state trước/sau, actual commit gain, censor/timeout, delayed reward, cost. Immediate delta WA/t không đảm bảo tối ưu vì sửa sớm có thể phá bố trí tốt cho nhiều bộ tiếp theo; so cùng initial state và continuation policy. 2×2 sharing off/on × static/adaptive trên cùng action set, budget CPU/RAM/wall, seed & input; standalone mạnh nhất luôn làm control. So graph construction × repair để phân biệt hiệu ứng. Training / test split và không học label từ heldout. Policy không được thay independent feasibility proof.

## 5. Decision matrix: 33 quyết định Astra C

| C | Quyết định Sol | Đích R0.7 |
|---|---|---|
| 001 | Giữ + làm rõ | score per test; raw tie |
| 002 | Chờ BTC cho phát hành | inventory license, trước/sau contest; research không đồng nhất nộp |
| 003 | Giữ X5 | open envelope, standalone |
| 004 | Cải tiến | target schedules + state reuse |
| 005 | Khôi phục | hull perimeter safe bound |
| 006 | Cải tiến | same-angle simultaneous constraints |
| 007 | Sửa bắt buộc | new validator; giữ toán đúng |
| 008 | Bác định nghĩa R05 | forbidden open, equality fixtures |
| 009 | Cải tiến | numeric intervals & broadphase worst-case |
| 010 | Baseline mạnh | D0 full-time |
| 011 | Nghiên cứu | rule choice riêng order |
| 012 | Thử sớm | D1 motifs/lattice |
| 013 | Baseline độc lập | D2 fixed sheet, điều kiện capability/rights |
| 014 | Giữ | bounded knapsack partial, không exact grouped dưới full profit |
| 015 | Sửa bắt buộc | measured strip offset, exact gap branch |
| 016 | Nghiên cứu ưu tiên | full initial augmented strip |
| 017 | Cải tiến | window crop count vs verify actual cost |
| 018 | Bác có phạm vi | 34 raw không rigid transform; không bác target |
| 019 | Cải tiến | shallow repair independent admissions |
| 020 | Nghiên cứu ưu tiên | simultaneous old/new, net lost positions |
| 021 | Giữ proof | clique/flow khi cạnh tranh slots |
| 022 | Nghiên cứu | SCC full residual vs force-edge oracle |
| 023 | Sửa bắt buộc | tri-state scope & version |
| 024 | Đối chứng chủ lực | D6 standalone & local |
| 025 | Cải tiến | b_j,b_H,b_C |
| 026 | Chờ | missing probe, G/E fragile |
| 027 | Giữ | E0, E1 |
| 028 | Nghiên cứu có điều kiện | E2,E4 |
| 029 | Nghiên cứu có điều kiện | E3/GNN nếu labels/chi phí |
| 030 | Sửa bắt buộc | three-phase supervisor |
| 031 | Giữ + làm rõ | atomic single parent commit |
| 032 | Thay ngưỡng cứng | effect paired, sensitivity family, cost |
| 033 | Tách | S1 registration song song, không cắt khoa học |

## 6. R0.7 — Contract Repair & Integration Blueprint (đề xuất bước kế)

Mục tiêu là thiết kế lớn cuối trước PC, không code gate nhỏ lẻ làm mất tổng thể. Không bắt thêm một vòng survey chung trước PC; mở survey có mục đích khi thiếu capability/claim. Đóng các đặc tả correction mà toán cho phép; giữ unresolved PC/BTC minh bạch. R0.5 archive immutable, patch map và R0.7 versioned.

Đầu ra đề xuất:
1. READ_FIRST + unified architecture and dataflow: D0–D6, adapter, supervisor, validator, state archive, E0–E4, S1.
2. Math/geometry/validator contract + fixture oracle (T15–T22 Astra, bổ sung duplicate/nonfinite, near-mirror, exact-fit, circles, output bytes).
3. State & target transitions: snapshots, raw/partial/oversize/near-feasible, certified, cross-target cold/warm schedules; capability registry, budget ownership.
4. Graph/optimization blueprint: P scope, clique/cut/SCC, keep/replace, shallow repair, continuous standalone, pseudocode & complexity incl worst case.
5. Adaptive decision/controller algorithm + factorial ablation, resource & observability contract.
6. PC build integration: dependencies pinned/feature flags; code ownership, workstream ABI/schema, native vs Python reference, baseline adapters, reproducible runner, deadline/kill output semantics, staged parallel implementation blueprint.
7. Experimental design + mechanism ledger: exploratory vs verification, paired effects, heldout, cost CPU/RAM/startup, failures; artifact/hash/provenance; full 120s judge-like calibration only after actual runs.
8. S1 contest-facing proposal truthful: problem→solution→advantages as intended design vs demonstrated evidence, candidate engines/rights pending, not claim performance or novelty unsupported. Ask BTC about actual conditions/rules/reuse, environment and checker tie/invalid. User has stated not yet registered; no registration action here.

Workstreams on PC (after approval): W0 canonical & fixtures, W1 independent verifier, W2 supervisor/IPC, W3 D0/D1, W4 D2/D3 adapter, W5 scoped geometry/graph + pool, W6 D4/D5/D6, W7 E policies & HPC, W8 runner/instrumentation, W9 registration/presentation. Can build parallel where contracts independent, integrate through common schema; independent fair baselines get full budgets; D2/D3 with and without D0, D6 standalone; tests with/without motifs and repair. No assumption code speed limits scope; stages allow fast screens and selection before confirm. Screen diverse families with e.g. 15/30 s ablation then 120s whole system; exact sample counts and seed schedule predeclare on PC after profiling, not hard-coded go/no-go. No claim current environment or CI proves validity.

## 7. Limits and disclosure

Source materials: uploaded A/B/C, B_FINDINGS, C_HISTORICAL_CROSSCHECK, DISSENT_AND_DECISIONS, SOURCE_REGISTER; local original r03–r05 and R03 Sol memo; P0/P1 data, metrics, raw/attempts/meta/control files; direct GitHub blob readback. Sol reconciled old data, not new solve, official checker, new paper review, performance experiment, training or submission. R0.5's open forbidden-set mistake and dispatch-loop risk are Sol design corrections. C's findings include both new proof arguments and repairs to claims, not independent new performance samples. Any conclusions about speed, winning, legal eligibility, exact library capabilities remain unverified. This record chooses a direction for design, not a final competition solver. No GitHub changes in this review.
