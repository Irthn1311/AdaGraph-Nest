# Tổ chức tìm kiếm và trao đổi trạng thái

## 1. Chu trình chính
```text
parse + canonicalize
prepare fallback output (n=0) + certify
derive safe bounds if available; mark estimate separately
run one or more initial engines with fair, deadline-bound resources
for each proposal/event:
    convert to canonical coordinates; retain useful working state
    if can produce complete kits under exact verifier:
        trim to complete kits, serialize, verify, commit best
    update target state, observations, resource ledger
while time permits and no certified tight global bound:
    choose eligible action: build / direct / motif / strip / repair / refine / restart
    choose snapshot and target k; allocate explicit wall-clock/resources
    run adapter; integrate immutable result and invalidate dependent views
    verify any promising complete output before commit
stop workers early enough for final output; emit best certified bytes exactly once
```
n=0 chỉ là safe fallback về bố cục với object {"placements":[]} theo đề, nếu protocol invocation đúng và vẫn hoàn thành invocation đúng giờ. Parent không đợi unresponsive worker quá deadline. Cận tight chỉ dừng search tăng n nếu verified n trùng certified U; có thể dừng ngay để giảm elapsed tie-break. Nếu U chỉ heuristic, không được hard stop.

## 2. State portfolio (tập trạng thái)
Giữ riêng các nhóm:
- Best verified n* (bytes, score), immutable. Nếu có nghiệm cùng n với topology khác, có ích cho repair nhưng không tự cải thiện score.
- Feasible working layouts từ engine khác nhau: same n, khác vacancy/topology/demand balance.
- Partial layouts có deficits d_i và excess counts; có thể không có set hoàn chỉnh.
- Near-feasible challenge k: density cao hơn nhưng còn violations, chỉ engine phù hợp xử lý.
- Motif/candidate caches và operator trace; không giữ tất cả proposal vô hạn.

Archive bounded và eviction theo memory: ưu tiên distinct promising topology, higher complete-kit count, lower deficit/violation, diversity. Không lấy bbox area hoặc compactness làm primary objective. So sánh within same target. n* archive luôn giữ được cả khi release/trim working. Khi engine trả stale proposal, hoặc revalidate từ nguyên snapshot riêng, hoặc loại bỏ; không merge theo assumption.

## 3. Target management
Bắt đầu target k=n*+1, có thể thử nhảy k khi builder/direct có khả năng tìm nhiều bộ ngay; không khóa search ở k hiện tại nếu k không feasible theo một heuristic. Xử lý oversize strip: giữ exact placements trong cửa sổ hợp lệ hoặc tái bố trí/trim; quét vị trí sheet có thể là heuristic, đảm bảo output rigid và không invalid. Không lấy strip length làm score nếu chưa chuyển sang sheet. Knapsack engine maximize total pieces hoặc area không đương nhiên tối ưu n; adapter hỗ trợ grouped quota/target hoặc dùng postprocessing/repair, ghi rõ mismatch.

**Hai bài toán khác nhau:**
1. Build-from-b: tạo bố cục từ b (đã biết trước lúc action), hướng tới b+1…; càng gần initial b càng dễ.
2. Rescue k: sau khi engine đang thử k, dùng retained subset và restore missing quota. Không lấy b hindsight sau khi thuật toán kết thúc để suy ngược lời hứa.

P0/P1 cho thấy fill-only time tập trung nhiều trên b raw; không phải bằng chứng policy optimal. So sánh hai task cùng input snapshot, target và thời gian gồm tạo pool.

## 4. Lanes (các nhánh chiến lược)
### Construction lane
D0 contact builder: ưu tiên theo quota, difficulty/shape geometry và best candidate score; đảo thứ tự, tie seed. D1 motif (cặp lồi/lõm, interlocking, T-like, periodic strips), pattern inventory vector; chọn pattern theo số còn cần và boundary. Có thể tháo pattern khi nó khóa một loại hoặc vùng. Không bắt buộc đóng từng bộ theo cụm nếu đề không yêu cầu. Motif context-free không đủ để bảo đảm placement trong scene.

### Global lane
Direct fixed-bin feasibility: target k, cần kq_i mỗi type, pose continuous; có thể dùng external solver nếu audit. Global construction bỏ qua pool graph nếu engine hiệu quả. Strip lane tạo arrangement ngắn/compact, dùng shift/crop/reinsert và verify sheet; không ép dùng full strip engine khi direct tốt hơn. Local continuous optimizer có thể giữ infeasible trạng thái và trả repaired exact poses. R0.5 đánh giá cách canonical state import/export, stop/seed và tension giữa direct kit semantics vs max-area.

### Repair lane — có thể từ bất cứ engine nào
1. Chọn snapshot S, k, compute d_i. Direct insert từ exact candidate; nếu đủ quota thì verify.
2. Chọn blocked candidate, query blockers. Release subset R có budget; tạo fixed subset F=S\R. Mọi instance bị tháo đều cập nhật counts; deficits tính lại từ F. Sau release, candidate cũ được kiểm lại, không chỉ xóa blocker ID.
3. Tạo pool P từ reinserted types + originally missing types + alternatives. Mọi candidate phải in-wall, non-conflict với F. Đếm d_i=max(0,kq_i−count_i(F)).
4. Capacity check và candidate graph:
   - Nếu chứng minh capacity<D trong P, chỉ loại fixed F/P branch; mở rộng pool hoặc chọn F khác.
   - Nếu capacity đủ, thử matching-supported edges, heuristic sequential reinsertion, conflict-aware finite solver.
   - Nếu graph partial, unknown pairs cần exact check trước acceptance; failed local pair thêm conflict, update.
5. Global verify rebuilt arrangement. Nếu fail, giữ trace, rollback, tăng/decrease release neighborhood hoặc lane khác.
6. Sau exact output, archive; có thể polish/compact để tạo gap cho kit tiếp theo.
Release N không cứng 1 hay 2. Với cùng branch, trình tự single, bounded ejection chain, joint reinsertion hoặc partial exact có thể compete. P1 single và joint đều đạt 13 trên 017, không chứng minh single thắng joint nói chung; single release có thể chạm nhiều blocker. Không mặc định càng giải phóng càng dễ vì deficit tăng.

### Finite exact lane
Với F cố định, candidate variables x_p∈{0,1}; mỗi placement đúng một type; quota sum_{p:type i} x_p ≥ d_i (hoặc equality nếu chỉ chọn deficits), pairwise x_p+x_q≤1 cho conflict đã chứng minh; clique cover optional. Chọn pool-only non-overlapping placements, không duplicate candidate/instance semantics. Cần loại missing conflict trước khi finalize; lazy verify with cuts là một lựa chọn. Feasible finite model -> cần global verify; infeasible only within model nếu all required constraints reflect pool and no erroneous pruning. Solver UNKNOWN/TIME_LIMIT khác INFEASIBLE. Không gắn exact label cho MIP heuristic chưa chứng nhận.

## 5. Quota-Capacity Competition (cạnh tranh sức chứa theo quota)
Mục tiêu: phát hiện sớm kiểu thiếu chỗ kết hợp giữa các type, dù mỗi type nhìn riêng có nhiều pose. Giả sử F hợp lệ, P finite exact candidate pool; tạo partition thành các clique thực sự conflict (singleton nếu chưa biết). Mỗi clique chứa tối đa một placement. Max-flow network:
- s -> type i, capacity d_i
- type i -> clique C_j, cap 1 nếu type có pose trong clique đó
- clique C_j -> t, cap 1
D = Σ_i d_i. Mọi completion trong P cho mapping tới distinct cliques, nên flow<D chứng infeasible với F/P. Nếu flow=D thì **chưa** đủ: conflict giữa clique, pose multiplicity hoặc geometrical relation có thể ngăn completion. Min-cut/Hall deficiency đưa ra nhóm type cạnh tranh; dùng làm feature cho mở rộng pool, thay blocker release hoặc chọn motif. Need exact pair witnesses để tạo clique, không lấy connected component/pocket làm clique.

Ví dụ giả lập (không phải kết quả test): kit q=(2,1,1), k=3, F counts=(5,2,3), d=(1,1,0), D=2. A có hai pose a1,a2, B có b1, ba pose nằm trong **một clique conflict đầy đủ** C1. Từng loại có pose nhưng max flow=1; branch không thể hoàn thành. Thử mở pool với b2 ở vùng khác, tạo C2; max flow=2. Có thể b2 vẫn xung đột a1/a2, vì các cạnh cross-clique bị relaxation bỏ qua; solve+verify trước khi commit.
Nếu release thêm A đang có, counts giảm A xuống 4, d_A tăng 2, D=3; phải reinsert cả A đã tháo. Không đánh đồng thêm vị trí với tăng capacity.

Các module thử độc lập: raw candidate count, per-type capacity, simple greedy clique relaxation, flow + deficiency, conditional matching support, full integer solver. Domain/edges thay đổi sau release; cut từ F/P cũ không prune F/P mới. Với matching support, edge không thuộc bất kỳ matching đạt D có thể loại khỏi completion finite theo certificate; phải recompute khi pool/clique partition thay đổi. Đối chiếu với prior art R0.3 (matching, all-different, clique covers) để dùng tốt thay vì gán độc quyền novelty.

## 6. Tương tác và khóa an toàn
- Construction → global: warm starts, engine không support import thì standalone.
- Global → local: incumbent verified hoặc partial shape poses được adapter validate scope; là hướng khai thác mạnh hơn chỉ chạy graph trên layout greedy.
- Pattern ↔ repair: motifs có giá trị seed, breakable; repair có thể sinh motif mới từ local success, chỉ cache sau kiểm.
- Graph → policy: deficiency, blocker breadth, candidate conflict density để chọn action; không dùng graph thiếu cạnh làm valid.
- Direct/repair → incumbent: mỗi improvement phải serialize & verify; không khóa best vì một heuristic score cao.
- Worker/engine proposals đến song song: message immutable, supervisor serializes commit, n monotonic, time budget chung. Stale relevant state chỉ làm giảm hiệu quả, không được làm sai output.

## 7. Decision loop không yêu cầu AI lớn
Ban đầu policy rule/adaptive statistics: ưu tiên objective, gain-to-time, feasibility of action, novelty-of-state (đa dạng trạng thái, không phải novelty học thuật). Có thể thêm supervised ranker/bandit sau khi có traces. Không dùng LLM sinh quyết định trong judge; không cần 2–3 model nhỏ hay gọi API. Đây là orchestration giữa các algorithm/solver modules, có thể có learned decision model nội bộ tùy evidence. Kiểm policy so với rule đơn giản và static portfolio cùng budget.
