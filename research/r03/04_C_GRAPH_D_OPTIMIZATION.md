# 04 — Trục C: đồ thị · Trục D: tối ưu và tìm kiếm

## C1. Ba đồ thị khác nhau, ba ngữ nghĩa

1. Shape compatibility graph (đồ thị tương thích loại hình): nút là loại hình, cạnh kèm một hoặc nhiều relative pose, footprint và slot metadata đã kiểm. Dùng cho motif/proposal, không phải chứng minh khả thi layout. Smart Nesting và periodic packing là prior art.
2. Blocker incidence graph (đồ thị quan hệ vật cản): bipartite giữa candidate pose p và placed item b; cạnh khi giữ b làm p vi phạm khe. Nếu b được release, cạnh có thể biến mất; trạng thái thay đổi theo revision. Metadata cost, clearance, candidate source.
3. Pose conflict graph (đồ thị xung đột tư thế): nút là các candidate p, cạnh nếu hai candidate cùng chọn sẽ vi phạm khoảng cách. Nếu mỗi nút có type và mỗi pose định nghĩa một bản sao có thể chọn, dùng quotas theo type; nếu có physical item identities thì phải thêm at-most-one pose cho một copy. Giải độc lập tập đỉnh hợp lệ chỉ trong pool; kiểm original geometry sau đó.

Không cần dựng mọi graph. Đồ thị 2 là quan hệ động gần một action, đồ thị 3 có thể dựng lười cho local pool, đồ thị 1 type cache. Đồ thị 2 không được dùng một mình thay đồ thị 3: hai mảnh chèn cùng không vướng incumbent vẫn có thể đụng nhau.

### Prior art và cơ chế đối chứng
[S07], [S08] Dotted-Board/CC đã rời rạc hóa pose, rồi đưa conflict constraints và clique constraints vào MIP. [S11] Shadoks dùng random translated placements, graph xung đột, quota, IP và repair; không xoay liên tục. [S09] Mosaic 2026 khai thác các vùng hình học được cùng các ứng viên phủ để tạo clique; incremental split một fragment khi thêm polygon, dùng tile lặp giảm preprocessing; có thể dùng edge clique cover để thay pair constraints. [S10] DB-PBBC 2026 ngược lại, tránh xây clique costly, duyệt trên inverse conflict graph, dùng bounding và forward-checking để cắt nhánh. Paper báo ưu thế trên nhiều ca rời rạc nhưng nêu thiếu primal heuristics ở các ca lớn chưa giải; bài toán/giới hạn thời gian khác. So sánh riêng preprocessing, feasibility search và model construction. [S27] GeoNest abstract xác nhận repair dựa trên failure target, pocket, explanatory pose và blocker, policy học chọn. Không tuyên bố blocker graph hoặc multiscale neighborhood là mới.

[S26] Andrade et al.: tightness (độ chặt của vertex) = số neighbor đang được chọn. Trong MIS thường dùng incremental tightness để tìm 1→2, 2→3 swaps. Chuyển sang bộ rập: số mảnh tăng chưa chắc số bộ tăng, and removed items must be accounted. Tăng số pose không thể thay thế mục tiêu quota. Không suy độ phức tạp O(E) của một thuật toán MIS cổ điển cho toàn bộ pipeline hình học.

## C2. Finite pose model — mô hình hữu hạn làm oracle

Cho F là tập mảnh giữ cố định, đã hợp lệ. P là các candidate của loại i đã kiểm tường và không va chạm F (có thể gồm pose cũ của released pieces). c_i(F) count cố định, b target incumbent. Chọn x_p∈{0,1}:

    maximize k, k nguyên, k≥0
    c_i(F) + Σ_{p:type(p)=i} x_p ≥ k q_i     với mọi i
    x_p + x_j ≤ 1                           với mọi cạnh (p,j) ∈ E
    Σ_{p ∈ P(copy)} x_p ≤ 1                 nếu dùng physical copy identity.

Nếu cần **chính xác** target k và F không có surplus, dùng equality kq_i; nếu giữ surplus trong F, dùng ≥ và trim kết quả, không làm bố trí hiện có sai hình học. Với fixed k, có thể tối ưu secondary residual/release cost. Nếu F được giữ nhưng có count vượt kq_i thì equality vô nghiệm giả, vì vậy cân nhắc trim upfront hoặc ≥. Mô hình này là re-formulation theo quota của finite graph prior art, không claim phát minh.

Nếu lựa chọn release cùng lúc, thêm y_b∈{0,1}, với B là các mảnh có thể bỏ khỏi incumbent; c_i(F)=c_i(original retained)−Σ_{b:type i} y_b nếu F mục tiêu bao gồm toàn original được phép release. Với p xung đột b, x_p ≤ y_b. Candidate p xung đột vật cản không được release phải bị loại. Tránh double count: pose cũ của b trong candidates chỉ được chọn nếu y_b=1 hoặc loại b ban đầu khỏi F và dùng at-most-one. Với copy đồng loại, count-based type quotas đủ để mô hình tồn tại bản sao mà không trùng vật, nếu ứng viên là pose unique và có demand capacity; nếu mẫu có nhiều bản sao gói block thì không còn đơn vị một candidate = một mảnh, phải mở rộng hoặc đổi model.

Đồ thị hữu hạn có thể solve bằng backtracking MRV (minimum remaining values, chọn biến ít lựa chọn nhất), CP-SAT/MIP nhỏ, branch-and-check hoặc local search. Chọn thuật toán dựa trên density, n_candidates, deficit size và runtime. Không tập trung global ILP trên toàn tấm chỉ vì có formulation; nghiên cứu cả hai hướng. Nghiệm feasible hữu hạn là pose thực có thể verify; infeasible hữu hạn chỉ là chưa đủ candidate under chosen F.

## C3. Giả thuyết R0.3: quota-capacity competition bằng clique partition và max-flow

Vấn đề: đếm d_i hoặc số pose khả thi riêng lẻ bỏ qua việc các loại cạnh tranh cùng vùng. Có thể hai loại đều có 20 pose, nhưng cả 40 pose chỉ là các cách đặt thay thế cho **một** mảnh. Điểm dựa vào #candidates sẽ tưởng dư thừa. Tìm tín hiệu trung gian rẻ hơn solve toàn graph.

### Xây thư giãn

Cố định target k và F. Đặt d_i=max(0,kq_i-c_i(F)). P_direct là các candidate đã kiểm với F và tường; mỗi candidate là tư thế của đúng một mảnh (không dùng block nhiều mảnh). Loại bỏ types không cần nếu không mất khả năng đạt target trong fixed-F insertion. Xây một **vertex partition** (phân hoạch đỉnh) C_1,...,C_r, trong đó mỗi C_l là clique thật (mọi cặp xung đột theo predicate hình học đã xác minh), candidate nằm trong đúng một clique; singleton luôn hợp lệ. Không nhầm vertex partition với edge clique cover của Mosaic/DB-CC: edge cover có thể chồng đỉnh, mục tiêu của ta là phân candidate thành nhóm capacity-one rời nhau. Có thể dùng các anchor cliques từ common intersection của hình giãn, nhưng phải tránh false clique do tiếp xúc tại đúng g; nếu dùng xấp xỉ cần proof cạnh/mỗi pair. Xung đột chứng minh từ original distances dưới ngưỡng an toàn.

Tạo flow network:
- source → type i với capacity d_i;
- type i → clique C_l nếu clique có ít nhất một candidate type i, capacity 1;
- clique C_l → sink capacity 1.

Gọi F_max là maximum integral flow. Nhu cầu D=Σ_i d_i. Khi F_max<D, không thể đặt toàn bộ missing types bằng P_direct trong điều kiện F giữ nguyên.

**Chứng minh (DERIVED).** Nếu tồn tại lựa chọn độc lập x đạt các thiếu hụt, lấy đúng d_i pose mỗi loại. Mỗi clique chứa tối đa một pose được chọn, do mọi cặp trong clique conflict. Gửi một đơn vị flow theo đường source→i→C_l→sink cho pose đã chọn. Mọi capacities được thỏa, tổng flow D. Do đó F_max≥D; nguồn capacity D nên F_max=D. Phản chứng F_max<D bác khả thi của pool. Ngược lại flow đủ không bảo đảm tồn tại pose set độc lập vì còn edges giữa các clique, lựa chọn copy identities và các ràng buộc khác đã được nới. Nếu P thiếu ứng viên, đây là cận trên năng lực của P, **không** phải cận trên của layout liên tục hay bài thi. Nếu F thay đổi, phải tính lại.

Với source capacities d_i, Hall-type obstruction (nhóm thiếu năng lực) có dạng tồn tại T subset of types: |Γ(T)| < Σ_{i∈T} d_i, với Γ(T) các clique chứa ứng viên thuộc ít nhất một loại T. Đây là biểu hiện min-cut của bài toán b-matching; dùng cho **relaxation** trên clique slots, không dùng trực tiếp trên các pockets có capacity chưa xác minh. Nguồn lý thuyết clique bound [S28] và Hall/max-flow [S29] có tiền lệ; cách đưa quota vào đây là giả thuyết triển khai. Tìm khả năng trùng nghiên cứu cụ thể trước claim novelty.

### Đối chiếu thêm với lý thuyết ràng buộc (trước khi claim mới)

Fomin et al. (2026) [S32] nghiên cứu Independent Stable Set với matroid constraints, trong đó partition matroid bao gồm giới hạn số đỉnh mỗi nhóm; phần rainbow-independent của bài xét cap 1. Đây là họ mô hình gần với quota theo type; đừng đánh đồng kết quả độ phức tạp đặc biệt của họ với pose graph tổng quát. Trong relaxation của ta, bỏ các cạnh giữa các cliques tạo hai phân hoạch, giới hạn d_i theo loại và 1 theo clique. Tập chọn khả thi của relaxation tương ứng b-matching giữa type và clique (có thể xem là hai partition matroids), nên max-flow là cơ chế chuẩn, không phải thuật toán đồ thị mới.

Régin (1994) [S33] đã áp dụng matching và alternating paths để lọc miền giá trị cho all-different constraints (ràng buộc mọi giá trị phải khác nhau). Một ứng dụng bổ sung cho R0.3: nếu flow đủ D, kiểm xem việc ép type i dùng clique C_l rồi giảm d_i đi 1 và bỏ C_l có còn flow D−1 không. Nếu không, bất kỳ pose của type i trong C_l đều không thể thuộc solution đạt quota **trong đúng P,F của lần tính**. Nếu có, chỉ là support trong relaxation, vẫn cần kiểm conflict giữa cliques. Có thể làm từ residual graph thay vì chạy max-flow toàn bộ mỗi edge, nhưng phải benchmark cost. Không dùng để loại vị trí vĩnh viễn khi pool/working state đổi. Quan sát trước đó về A chiếm slot duy nhất của B trở thành ràng buộc có thể kiểm trên pool. Đây là chuyển giao constraint propagation, không claim mới về matching. Điều nghiên cứu còn mở là hiệu quả trực tiếp đối với complete-kit nesting, cách sinh partition hình học vừa rẻ vừa chặt, và phối hợp construction-repair under deadline.

### Ví dụ minh họa, không phải kết quả thực nghiệm

Target thiếu A=2,B=1. 3 nhóm clique:
- C1 chứa nhiều pose A và một pose B.
- C2 chứa nhiều pose A và B.
- C3 chỉ chứa pose C không cần.

D=3, Γ({A,B})={C1,C2}, tối đa 2 slot. Đếm raw candidates có thể rất lớn nhưng không đủ quota trên pool. Chỉ tăng sample cho C1/C2 không giúp nếu tất cả vẫn thuộc clique cũ; cần sinh ở vùng khác, loại blocker hoặc thay construction. Sau khi thêm C4 thật chứa A, max-flow có thể đạt 3; vẫn phải check xung đột giữa cliques. Một clique partition quá thô/loose có quá nhiều singleton, F_max có thể luôn đủ dù candidate set vô nghiệm. Mục tiêu là tín hiệu có ích, không tối ưu số clique bằng bài toán NP-hard đắt.

### Dùng tín hiệu ở ba vị trí — kiểm từng tác dụng
- Construction: trước khi đặt một pose, ước lượng mất candidate capacity của các types khác; ưu tiên không làm mất khả năng hoàn thành k. Nếu drop chỉ do pool cũ lỗi revision, làm mới pool rồi mới xếp hạng.
- Repair: sau khi thử release B0, tạo pool gồm deficit mới và candidates trả lại loại bị release; dùng min-cut chỉ ra type nhóm nào thiếu, mở thêm vùng/refinement. Không giảm quota khi bỏ blocker.
- Controller: so D–F_max, candidate number/diversity, clique size, trạng thái flow có đủ nhưng exact search thất bại, để chọn generate/repair/restart. Không diễn giải một min-cut là blocker vật lý duy nhất.

Có thể incremental partition/flow sau move, nhưng revise edges và bỏ candidates invalid. Cần tìm clique rẻ: greedy kiểm pairwise với nhóm nhỏ, hoặc anchor points đã xác minh common cover của padded interiors. Giới hạn pool/size. Nếu kiểm clique tốn hơn solve, dùng simple scarcity/forward checking. Không nên build toàn graph chỉ để chạy relaxation. Đối chứng #poses, per-type maximal disjoint approximations, greedy blocker count, matching bỏ conflicts, local direct branching, no-flow. Đo cả tỷ lệ false negative **đối với liên tục** (chỉ chẩn đoán bằng search bổ sung, không ground truth) và soundness với exhaustive oracle hữu hạn.

## C4. Reinsertability frontier (biên khả năng trả lại vật cản)

Cho candidate p cần B(p) blockers. Chi phí đơn giản |B(p)| không nói được B có thể trả lại; cần đếm deficit sau release theo loại:

    d'_i=max(0,k q_i - c_i + count_i(B) - count_i(admitted)).

Nếu xóa một mảnh không cần thiết (surplus), cost quota khác với loại bottleneck. Tuy nhiên không chỉ ưu tiên mảnh surplus vì có thể là cấu trúc giữ khoảng trống tốt. Proposed features: size/type of B, # candidate poses cho từng released type, độ đa dạng vị trí, d' sau release, clique-flow shortage, local clearance, độ hỗn loạn của contiguous obstacle set, ước lượng refinements. Một score thấp không là chứng nhận vô nghiệm; dùng chọn action under budget.

Neighborhood expansion:
- direct (B rỗng), resample/refine;
- one-admission release (1 hoặc nhiều blockers), thử reinsertion;
- ejection chain (chuỗi giải phóng và trả lại), bounded depth và cost;
- multi-admission/joint exact local pool; compare to sequential ở cùng neighborhood/time;
- remove contiguous pocket region + geometry backend resolve; có thể chấp nhận working loss tạm;
- full global perturb/restart nếu local bị kẹt hoặc pool nghèo.

Cần transaction: snapshot working state, release, add, repair, verify, commit/rollback. Không bao giờ xóa incumbent đã giữ. Đối chứng E (continued solver) phải dùng toàn cùng ngân sách, không chỉ phần residual nhỏ hơn. Snapshot origin, search state (resume được thật hay chỉ layout warm start), cost export/import, thread count cần log.

## D1. Không gian tìm kiếm toàn cục và cục bộ

| Họ | Cơ chế | Vai trò và giới hạn |
|---|---|---|
| Continuous separation/compaction | Với target copies cố định, tối ưu pose để giảm loss, shrink strip hoặc fit sheet | Sparrow/S; geometry xấp xỉ không thay checker, loss zero phải kiểm khe; toàn bộ khởi tạo tính time |
| Native fixed-sheet feasibility | Đặt trực tiếp kq_i trên sheet, gradient/trigonometric/local | PackingSolver/F kiểm chế độ thực, góc, circle, wall, gap, license |
| Constructive beam/GRASP/multistart | Sinh layout từ order × pose policy, retain best and diversify | D1 độc lập trước kết hợp; beam nhiều nhánh làm chậm |
| Local discrete exact | Use finite pool, small quota, CP/MIP/BBC | Exact trong pool; cost model/graph phải tính đủ |
| LNS/ALNS | Ruin–recreate theo deficit/pocket hoặc random; sửa bằng một backend | Có thể dùng cùng geometry; so with simple destroy/repair and full baseline |
| LP compaction/separation | NFP active edges + slack, coordinated movement [S13] | Khi góc/pattern fixed neighborhood; update active relation, verify nonlinear rotation |
| Native hybrid | Chọn engine dựa trên state/style, không khóa architecture từ đầu | Chỉ dùng component có value; keep robust adapter |

Sparrow guided local search đã tăng trọng số va chạm dai dẳng và tái cấu hình; PackingSolver có nhiều chế độ và selector. Học từ failure chỉ đáng giá khi có dữ liệu phản ánh nguyên nhân. Nếu tấm đã hoàn thành b và kỳ vọng b+1 rất khó, có thể đổi target/seed/layout thay fixed incremental search. Không lấy layout dài >6000 đã đủ copies làm incumbent; có thể làm raw working nguồn trim nếu vượt biên nhỏ, hoặc dùng bounded rescue. Phân biệt build-from-b và rescue-k. Cận diện tích không đủ để suy khả năng đạt b+1 thực tế.

### Mô hình quản lý nhiều mục tiêu nội bộ nhưng một điểm thi

Main objective = certified complete-kit gain. Internal search có thể dùng lexicographic (thứ tự ưu tiên): target quota satisfaction; violation loss / missing counts; potential capacity; time/effort. Điều chỉnh để không cấm mọi bước giảm proxy (local minimum) nhưng giữ feasible best riêng. Không đổi WA thành weighted occupancy. Pareto archive có thể dùng nhiều layout cùng b với hốc/candidate potential khác nhau; chi phí bộ nhớ, độ đa dạng và hiệu ứng upgrade phải đo.

## D2. Những gì cần kiểm trước khi chọn kiến trúc
1. Candidate graph cùng pool oracle: sample tiny finite pool, brute force; verify no false clique edge; if flow<D but brute force feasible => bug. Không benchmark hệ thống ở đây.
2. Matched states on real instances: tạo pool bằng A chung; cùng target, F, time/release cap. Compare direct/greedy/forward-check/MIP, clique-flow-guided generation, continued baseline. Cạnh tranh observed and oracle finite truth.
3. End-to-end: graph construction + choice + search + validation cùng 120 s vs strongest eligible. Graph có thể cho tín hiệu trong cả build và repair, vì vậy thí nghiệm factor x/y (build only, repair only, cả hai, no signal), không so một hybrid được cấp thêm time với baseline yếu.
4. Nếu min-cut không đáng giá, giữ interface truyền deficit/count và reinsertability simple, không bỏ mục tiêu/tầm nhìn. Nếu finite exact solve thắng ở neighborhood nhỏ, mở rộng budget-aware. Nếu global finite graph thắng đủ mạnh, cho nó cạnh tranh vai trò engine chính. Không mặc định graph chỉ phụ trợ hoặc bắt buộc.
