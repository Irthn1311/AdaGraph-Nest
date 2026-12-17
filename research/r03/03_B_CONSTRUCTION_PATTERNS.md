# 03 — Trục B: xây dựng bố trí, mẫu lặp và quota

## B1. Xây dựng có mục đích trước khi sửa lỗi

Bottom-left fill (BLF, đặt trái/dưới có lấp hốc) tạo nghiệm tuần tự. [S16] Dowsland et al. (2002) phân biệt cách chỉ thêm phía trước packing front với cho phép lấp lỗ ở phía sau: phương án thứ hai có nhiều lựa chọn hơn nhưng cần hình học NFP. Bài nghiên cứu không cho xoay mảnh, vì vậy chỉ chuyển giao cơ chế sinh position. Beam search trong R0.1, best-fit theo tình trạng hốc và thứ tự các loại cung cấp ba đối chứng.

Tại target k, lựa chọn loại i và pose p có thể dựa trên:
- d_i = max(0,kq_i-c_i) deficit (thiếu hụt quota);
- affordability (khả năng đặt): số/độ đa dạng pose khả thi, capacity proxy, không chỉ diện tích;
- chi phí chiếm residual pocket và biên layout;
- opportunity cost (chi phí cơ hội): đặt i có thể ngăn j lấp nơi duy nhất của j.
- deadline và khả năng hoàn thành thêm một bộ nhanh.

Đặt hết loại kích thước lớn trước, xen kẽ theo set, đặt cùng loại liên tiếp, round robin theo loại và quota-aware greedy đều là chính sách cạnh tranh. Round robin đã có prior art (Wang [S12] dùng điều phối các bin khác bài toán; [S25] hyper-heuristic có chính sách đặt cùng loại trước). Không mặc định một order là tốt; việc đòi đặt từng set liền nhau có thể hạn chế nghiệm. D0 AABB fallback ưu tiên có bộ sớm; D1 contact-based là đối chứng mạnh hơn và phải đo đủ ngân sách như backend khác.

## B2. Từ motifs đến "pattern reservoir" (kho mẫu)

Trên tấm có nhiều bản sao, ta có thể chuẩn bị các quan hệ tương đối P:
- Pair template m=(i,j,θ_i^rel,θ_j^rel,Δt), lưu các poses và shape count vector v_m.
- Cluster template chứa nhiều shape từ 1–2 hoặc nhiều hơn kit, nhưng không yêu cầu đủ set.
- Repeated motif (mẫu lặp): một mẫu với vector tịnh tiến lattice a,b; xác nhận gap giữa các bản trong và qua biên.
- Soft motif (mẫu mềm): dùng tương đối làm seed, có thể tháo/di chuyển khi va chạm biên. Rigid motif chỉ hợp nếu giữ cấu hình đem lại lợi ích.
 
Nguồn [S05] cho thấy nới vách tưởng tượng giữa các chu kỳ có lợi ở một số layout: không bắt buộc mỗi cell motif nằm trong một hình chữ nhật riêng. [S06] dùng clustering/hộp trước khi giải knapsack, rồi column generation (sinh cột) để xử lý demand cutting-stock. PackingSolver đã ghi nhận periodic/mixed blocks trong R0.2. Cặp ghép, mixed motif, mẫu chu kỳ không tự tạo tính mới.

Thiết kế reservoir: key canonical theo type multiset và transform tương đối (không mirror); metadata d_min nội bộ, bounds, footprint proxy, counts, orientation, geometric provenance, seam compatibility. Không cache lời giải theo file identity. Hộp bao giúp đánh giá hiệu quả thể tích/hình học nhưng chồng hộp vẫn có thể xếp đúng nếu hình lõm đan xen, nên không khóa cứng hộp. Đối với repeated pattern trên tấm hữu hạn, sau khi expand phải kiểm từng mảnh với tường và các hàng xóm. Không chứng nhận infinite lattice nếu chỉ kiểm một số neighbor shifts mà không có cận để chứng minh các shift còn lại đủ xa; không cần chứng nhận vô hạn để verify layout hữu hạn.

## B3. Mô hình chọn mẫu theo quota

Giả sử tại target k có phần quota còn thiếu d. Với motif m, v_m∈N^m là vector đếm loại, y_m số lần dùng motif, u_i số singleton:

    Σ_m v_mi y_m + u_i = d_i,  y_m,u_i ≥0 nguyên.

Đây chỉ là bài toán đếm. Nó không chứng minh tất cả motif đặt vừa. Có thể nới ≤ để cho phép nghiệm dở trong working state. Chọn mẫu theo weighted deficit completion (tiến độ quota có trọng số) và chi phí hình học/time, ví dụ:

    score(m|s) = Σ_i λ_i(s) min(v_mi,d_i) - μ footprint_proxy(m)
                 - ν estimated_reinsert_or_boundary_cost(m).

Các trọng số chưa chốt. footprint của motif không cộng được chính xác do có thể đan xen, phải đo chi phí giải geometry khi tính điểm. Không ép mọi mảnh phải đi theo motif; nếu v_m vượt d ở một loại, có thể dùng một subpattern, hoặc tạo working state dư rồi trim, nhưng không nhầm count dư là bộ mới. Singleton luôn có sẵn.

### Nguồn của λ_i (shadow price, trọng số khan hiếm)
1. Baseline uniform và d_i/q_i: không cần graph.
2. Scarcity proxy = d_i/max(1,estimated capacity_i), weight capped: không xem raw số pose là capacity thực.
3. Nếu có candidate pool và conflict relaxation, lấy bottleneck theo min-cut hoặc dual từ LP (xem trục C). Không cần học sâu để có thông tin giá trị; update khi layout revision đổi.
4. Learned ranker (bộ xếp hạng học được) từ matched trajectories nếu dữ liệu đủ, so với 1–3.

Trường hợp q_i lớn không tự đồng nghĩa khan hiếm. Nếu chỉ có một pocket duy nhất cho loại nhỏ nhưng nhiều vị trí của loại lớn, việc ưu tiên diện tích lớn có thể chặn cả bộ. Tương tự, nhiều pose gần nhau trong một pocket không tạo ra nhiều capacity. Trục C sẽ cung cấp tín hiệu chung cho construction và repair.

## B4. Mô hình hai pha, ba loại archive

- Phase build: lấy incumbent an toàn nhanh bằng D0/D1 hoặc engine đã xác nhận; tạo primary layouts, motif placements hoặc exact-target seeds.
- Phase refine: từ mỗi layout đã có b, chọn tiếp tục k=b+1 bằng cách thêm bộ, tái build, compaction hoặc repair. Duy trì working pool khác với certified best.
- Archive certified: best b (tie runtime là tiêu chí thi; không thay nghiệm sớm chỉ để tăng điểm thay thế khi đã dừng).
- Archive working: một vài bố trí cùng b nhưng khác residual state; score mục tiêu k, deficit, near-feasible rank; giới hạn memory, diversity.
- Archive template: các thế ghép hình học độc lập layout; chỉ dùng trong quá trình giải instance hoặc theo quy định cho phép library chung. Không lưu bảng nghiệm mẫu train để khớp file test.

Candidate availability = các tư thế trực tiếp còn dùng được với phần giữ nguyên. Không phải tất cả working layouts có cùng b đều tương đương về upgrade. Chỉ dùng thống kê có tại thời điểm quyết định; label theo b cuối là leakage hồi cứu.

### Ví dụ cơ chế thất bại (ví dụ thiết kế, không phải kết quả benchmark)

Hai loại A,B, q_A=q_B=1. Bố trí đang có b=5, target 6. Có hai hốc H1, H2; H1 nhận cả A/B, H2 chỉ A. Nếu greedily đặt A ở H1 (vừa hơn chút), B không còn vị trí. Đặt A ở H2 và B ở H1 hoàn thành bộ. Mô hình count đơn lẻ sẽ đánh giá A có hai lựa chọn, B một; trong trường hợp nhiều types và overlapping placements phải xét cạnh tranh giữa các lựa chọn.

Nếu H1 có thể chứa hai vật thể không va chạm, không được giả định capacity=1 vì cùng tên hốc. Chỉ clique (mọi pose pair trong nhóm xung đột thực) mới có cap 1 hợp lệ. Ví dụ này là động lực nối A/B/C, không khẳng định candidate graph giải mọi rãnh hình học.

## B5. Ba giả thuyết có thể bác bỏ

| ID | Treatment | Comparator phù hợp | Khi không chấp nhận |
|---|---|---|---|
| B-H1 | contact + hole filling + quota-aware type choice | same candidate pool, fixed size/random/round robin order; D1/S/F full runtime | quality không tăng hoặc overhead ăn mất time |
| B-H2 | soft mixed motif + residual quota | native mixed periodic/blocks của PackingSolver, same builder no motif/pair only | patterns quá cứng, boundary waste, b không tăng |
| B-H3 | quota-capacity/min-cut guide cho initial layout và from-b build | cùng candidate generation với deficit-only và #poses-per-type | không phát hiện bottleneck hữu ích, tăng bias hoặc tốn search |

Lập motif ở cấp kiểu thay vì vật thực không chứng minh tiết kiệm tổng chi phí. Đo count mẫu sinh, mẫu dùng, template expansion validity, thời gian tạo cache, tỷ lệ re-used, số bộ sau build, ích lợi compaction, khả năng upgrade từ b. Một mẫu tăng occupancy nhưng giảm bộ không tốt theo đề. So hiệu ứng case-by-case, không coi raw count toàn tập là metric duy nhất. Mục tiêu là phương pháp xây dựng đủ mạnh để cạnh tranh độc lập trước khi ghép repair.
