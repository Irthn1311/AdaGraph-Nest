# 02 — Trục A: hình học tính toán · Trục F: hiệu năng hệ thống

## A1. Không gian cấu hình và sinh tư thế

Một pose (tư thế) của mảnh i là (θ, t_x, t_y). Biểu diễn bằng hình gốc cộng transform, không giữ các đa giác đã xoay nhiều lần liên tiếp. Đĩa tròn chỉ có tâm, bán kính bất biến. Không đưa rotation dư thừa của đĩa vào search.

Ở hai góc cố định, tập vị trí t tương đối làm hai hình A,B cách nhau không quá g có thể biểu diễn bằng Minkowski sum:

    N_g(A,B) = A ⊕ (-B) ⊕ Disk(g).
    dist(A, B+t) < g  ⇔  t thuộc vùng forbidden theo khoảng cách nghiêm ngặt.

Phải phân biệt tập đóng ≤g với vi phạm <g; đúng g hợp lệ theo luật lý tưởng. Với lỗ/rãnh, không thể coi polygon boundary hay hull là đủ. NFP (no-fit polygon, vùng tịnh tiến không vừa) dạng offset có cung; không biến offset polygon xấp xỉ thành hình gốc. IFP (inner-fit polygon, miền đặt vừa) là miền t bên trong tấm. Tấm chữ nhật nên IFP của một hình đã xoay là hình chữ nhật xác định bằng min/max đỉnh hoặc radius, không áp khe giữa mảnh và tường. [S14] có tài liệu về Minkowski sums, decomposition và offset có kiểm soát sai số; [S15] khảo sát BL/IFP, [S16] đặt có lấp hốc với NFP nhưng không xoay.

Ở arbitrary rotation (xoay tự do), không thể cache mọi θ. Dùng góc tương đối: với A tại θ_a,t_a và B tại θ_b,t_b, đưa về frame A bằng R(-θ_a)(t_b-t_a), θ_rel=θ_b-θ_a. Khóa cache theo (type_a,type_b, θ_rel thực sự rời rạc, gap, variant geometry). Không dùng proxy ở góc bucket để kết luận chính xác về góc lân cận. Thư viện cần biết chiều tương đối và symmetry (đối xứng quay được xác minh), không tự coi mảnh trái/phải là cùng một loại hoặc cho phép lật.

### Candidate generator (bộ sinh ứng viên) — ba cơ chế phải cạnh tranh
- Contact seeds (hạt giống tiếp xúc): vertex–edge, edge–edge, tiếp xúc tường, đỉnh/giao biên NFP–IFP. Hợp với mảnh nhiều cạnh thẳng, có thể tạo thế xếp sát; không bao phủ mọi optimum của góc liên tục.
- Pocket seeds (hạt giống hốc): vùng trống lớn, cực đại clearance, các lỗ sau packing front; sinh góc từ cạnh/normal hoặc xoay tinh. Clearance của điểm tâm không bảo đảm toàn mảnh nằm vừa; dùng như ranking.
- Continuous refinement (tinh chỉnh liên tục): dịch/xoay quanh seed, chấp nhận working state có overlap dưới kiểm soát, coordinate descent hay local optimizer. So loss có tính khoảng cách/tách với diện tích overlap; overlap-area bằng 0 tại tiếp xúc chưa đạt g.

Mọi phiên bản trả cùng loại Candidate: shape_id, pose, source, geometry flags, cost, state_revision. Candidate không phải layout đã chứng nhận. Tách phần sinh và phần chọn để so đúng C/E.

## A2. Cận chuyển động do xoay (DERIVED, ý tưởng chuyển giao từ motion planning)

Giả sử hình compact B, tâm quay cố định, bán kính bao r_B=max_{p∈B} ||p||. Với góc θ_0 và góc khác θ_0+δ, |δ|≤π, mỗi điểm di chuyển tối đa 2 r_B sin(|δ|/2), vì độ dài dây cung. Nếu cả tịnh tiến lệch ≤ρ, Hausdorff distance (khoảng cách Hausdorff) giữa hai pose không vượt:

    h = ρ + 2 r_B sin(Δ/2),  |δ| ≤ Δ ≤ π.

Với hình A cố định, khoảng cách tập hợp d(A,B_pose) là 1-Lipschitz đối với Hausdorff distance của B, nên:

    max(0, d_0-h) ≤ d(A,B_pose) ≤ d_0+h.

Chứng minh: với mọi điểm tương ứng trên B, chênh vị trí không vượt h. Dùng bất đẳng thức tam giác trên cặp điểm đạt infimum ở cả hai chiều. Với cả A chuyển động, cộng cả h_A và h_B. Không yêu cầu B lồi; r_B tính từ điểm gốc transform, không tự dùng inradius.

Hệ quả cho một ô translation × rotation có đại diện trung tâm:
- Nếu cận dưới d_0-h đã chắc chắn ≥g, mọi pose trong ô đạt khe với A.
- Nếu cận trên d_0+h chắc chắn <g, tất cả pose trong ô vi phạm với A.
- Nếu hai phía không phân biệt được, subdivide (chia nhỏ) hoặc kiểm geometry ở các pose ứng viên.

Tương tự, min signed wall clearance đối với 4 half-plane của tấm biến đổi không quá h; dùng cận để sàng lọc containment, không áp g ở tường. Cần khoảng tin cậy số học cho d_0, h và biên góc; dùng cận dưới/trên bảo thủ, kiểm cuối bằng original geometry. Không dùng kết quả nếu d_0 chỉ là proxy không có cận sai số; không phủ mọi poses chỉ vì đã chia một số ô.

[S17] LaValle thảo luận kiểm đường liên tục dựa trên clearance và biên dịch chuyển; công thức trên được dẫn xuất cho pose cell, không nhận là định lý mới. Cách dùng trong AdaGraph là HYPOTHESIS: ưu tiên chia các ô gần biên hoặc đang có nhiều loại tranh chấp; dừng sớm những ô chắc chắn bị blocker. Có thể đắt với mảnh dài và góc rộng, h lớn nên prune ít. Cần so với fixed angles + refinement và budget-aware sampling, đếm cả chi phí dựng ô.

## A3. Các tầng kiểm tra và proxy

| Tầng | Cơ chế | Cách sử dụng an toàn |
|---|---|---|
| P0 | AABB (hộp bao song song trục); khoảng cách hình chữ nhật bao | Nếu cận dưới distance hộp ≥g, bỏ narrow-phase cặp đó. Hộp chồng không kết luận va chạm |
| P1 | Convex hull (bao lồi), bounding circles (đĩa bao) | Bao ngoài disjoint đủ khe thì hình gốc cũng đủ. Hull overlap không có nghĩa hình lõm overlap |
| P2 | Poles/piers (đĩa/đoạn bên trong), inner proxy | Nếu hai tập con thực sự gần <g, hình gốc cũng vi phạm. Proxy không đụng thì chưa đủ xác nhận |
| P3 | Original geometry: cạnh, containment, đĩa | Khoảng cách segment–segment, point–segment, kiểm giao/chứa; disk–disk analytic, disk–polygon analytic |
| V | Independent validation (kiểm độc lập) | Parse byte JSON, reconstruct rigid transform gốc, tất cả biên/khe/quota/count. Không dùng cache của search làm nguồn duy nhất |

Jagua [S18] đã có hazard quadtree, surrogate fail-fast và simplification (giản lược) theo hướng bảo thủ. Không claim pipeline P0–P3 mới; so với backend này. Bảo thủ theo hướng an toàn có thể loại thế hợp lệ, nhất là rãnh hẹp. Nếu không dùng proxy như proof, phải ghi nó là heuristic và cho phép đường khác. GJK [S19] tính distance của đối tượng lồi qua support mapping (ánh xạ điểm cực trị); hữu ích cho hull hoặc convex decomposition đã xác nhận union bảo toàn. GJK trên original hull không phải distance hình lõm. Khi một polygon nằm hoàn toàn trong polygon khác, chỉ kiểm giao cạnh sẽ miss; phải kiểm containment. Với disk–polygon: nếu tâm nằm trong polygon hoặc disk chạm/cắt, distance tập hợp bằng 0; ngoài polygon distance bằng max(0,d(center,P)-r). Disk–disk max(0, ||c1-c2||-r1-r2).

## A4. Distance field và raster (trường khoảng cách và lưới)

[S22] Felzenszwalb & Huttenlocher có EDT (Euclidean distance transform, biến đổi khoảng cách Euclid) trên grid sampled functions với thời gian tuyến tính theo số ô. Dùng EDT đề xuất pocket lớn hoặc tâm có clearance, đánh giá ứng viên rẻ. Độ phân giải 1 mm có thể tương đương khe thi; phải giữ pipeline vector gốc. Raster không được dùng thay proof. Một mask overapproximation (bao ngoài) có thể dùng để chấp nhận an toàn khi masks cách nhau theo cận bảo thủ; mask intersect không đủ kết luận invalid. Underapproximation (tập con) có thể dùng để bác pose bằng witness vi phạm; empty intersection không chứng minh fit. Nếu không chứng minh hướng bao, chỉ ranking.

[S23] Umetani & Murakami 2022 dùng double scanline (đoạn pixel liên tiếp trên hàng/cột) và corner detection cho coordinate descent. Hướng này có thể gợi ý broad-phase cho vùng cục bộ và nén mask, nhưng công trình đánh giá ở 1200 s không gồm tạo NFP/corners; không dùng speedup của số calls như speedup end-to-end của đề.

Câu hỏi: thời gian dựng pocket field toàn cục, update cục bộ hoặc cache theo revision có đáng giá so contact-only? Đo recall ứng viên tốt: pool union/repeated exact search trên các snapshot cố định; không suy ground truth liên tục.

## F1. Bố trí bộ nhớ, tăng tốc truy vấn cục bộ

Phân biệt type-level geometry (hình gốc, cạnh, hull, decomposed pieces, mẫu góc) và pose-level geometry (transform, AABB, index node, revision), bởi nhiều bản sao cùng một loại. Lưu read-only type cache dùng chung; pose nâng revision khi dịch/xoay. Lưu AABB và biến đổi dễ truy cập. Không precompute mọi pair of physical copies; ưu tiên type pair tương đối, cache LRU giới hạn byte và đếm hit/miss/evictions. Tổng memory có thể tăng theo số cặp loại × angles × cạnh; không giả định mọi cache có ích.

Chọn broad-phase theo workload:
- Dynamic AABB tree (cây hộp bao động) cho bố trí sửa thường xuyên, sizes khác nhau, vùng truy vấn ngẫu nhiên. [S24] Box2D là tài liệu kỹ thuật minh chứng cấu trúc đệm và query, không phải solver nesting.
- Grid/hash (lưới/băm) để tìm cặp gần nhanh khi size và mật độ tương đối đều; shape lớn có thể chạm nhiều cell. De-duplicate pairs và bảo toàn cận biên.
- Sweep and prune (quét và lọc trục) cho kiểm hàng loạt layout tĩnh/ít dịch; tránh duy trì thứ tự quá đắt dưới nhiều move lớn.
- BVH cạnh/convex components nếu số đỉnh lớn và repeated queries. Lưu bounds cùng transform; không cập nhật toàn tree nếu dùng local coordinate và transform query.

Layout có số mảnh N=bQ, với Q≤40 nhưng b không cố định theo test. Kiểm tất cả cặp một lần là O(N²) pair queries; không tự động nghĩa toàn runtime O(N²v²) vì narrow-phase, axis/loss và phân bố mật độ khác. Graph candidate pool P có thể đến O(P²) edges; không dựng đầy đủ nếu chỉ cần blocker queries, clique partition hoặc local adjacency.

## F2. Batching, SIMD và song song hóa (chưa chốt backend)

- Structure of arrays (SoA, cấu trúc các mảng) cho min/max x/y, angle, center, type_id và bitmap trạng thái; dễ vector hóa các AABB gap checks theo lô. AoS vẫn có thể tốt cho truy cập pose đầy đủ. Đo thực tế chứ không mặc định.
- SIMD có thể lọc nhiều khoảng cách bình phương tại AABB/disk stage; không tính sqrt nếu so với g² và điều kiện dấu đúng. Dùng f64/rounded bounds; không bật unsafe fast-math trong verifier; predicate near threshold phải có đường kiểm kỹ.
- Dùng angle transforms theo batch/cache; tính sin/cos một lần cho pose hoặc exact angle key. Kernel GJK/hull có thể warm start support index từ query gần, frame coherence [S19]. Không reuse kết luận hit/miss khi revision đổi.
- Worker độc lập multi-start/parallel neighbor search; shared verified incumbent, immutable inputs, per-worker RNG và local scratch. Tách deterministic reproducibility mode khỏi racing mode. Không tính luồng được cấp thêm như cải tiến thuật toán.
- GPU chỉ có ý nghĩa nếu batch dense đủ lớn, có GPU trong môi trường thật và data transfer/launch nhỏ so compute. Bắt đầu thiết kế interface chứ không chọn GPU vì AI. Không bắt buộc GPU ở bài offline nếu BTC không xác nhận.
- Deadline monotonic chung; worker cần cancellation/cooperative chunk, quá hạn geometry/serialize không được làm mất output. Ước lượng end-stage reserve từ latency thật, không chia cứng tùy tiện.

## F3. Phép đo để ra quyết định

Tách time: parse/cache/preprocess/candidate generation/broad phase/narrow phase/graph build/solver/validator/export. Đếm candidate attempts, broad rejects, exact calls, graph nodes/edges, updates, cache hit %, memory peak, threads, CPU time, wall time, trace bytes, time-to-first and time-to-best verified kits. Đo cùng snapshot và cùng search seed nếu cơ chế không đổi; sau đó full 120 s để đo quality-runtime tradeoff. Amdahl: nếu phần tối ưu chiếm f thời gian và speedup kernel s, tổng speedup lý tưởng 1/((1-f)+f/s), chỉ trong điều kiện workload không đổi. Search thay đổi số candidates -> đo end-to-end lại.

Không thực hiện benchmark vòng này. Đầu ra của A/F cho R0.4 là Candidate/GeometryQuery contract, exact verifier, profile schema, angle-cell bounds tùy chọn và danh sách backend đối chứng. Quyết định nào dùng NFP, scanline, EDT, AABB tree, SIMD/GPU dựa trên hình học thực và chi phí đã đo.
