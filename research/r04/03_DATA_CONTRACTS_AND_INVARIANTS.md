# Hợp đồng dữ liệu, hình học và nghiệm hợp lệ

## 1. Official input/output (biên ngoài)
Ví dụ schema minh họa, không phải test chính thức:
```json
{"L":6000,"W":1500,"pieces":[{"id":"P","quantity":2,"vertices":[[0,0],[40,0],[40,20],[0,20]]},{"id":"C","quantity":1,"radius":5}]}
```
Output là object có khóa placements; fallback hợp lệ theo đề là {"placements":[]}; từng placement có set_id, piece_id, vertices (đa giác) hoặc center (tròn). Dùng đúng dimension/format/number theo schema chính thức; không truyền pose matrix, score, metadata hoặc logs vào output. Đỉnh polygon xuất cùng correspondence và thứ tự gốc. set_id nhóm theo số lượng bộ, không bắt buộc bố trí từng bộ thành cụm. Khi chưa có nghiệm, object có placements rỗng là fallback biểu diễn không có bộ. Cần xác nhận official invocation và chính sách drop invalid sets/invalid test (có dấu hiệu mô tả không đồng nhất trong tài liệu). Thiết kế fail-closed độc lập, không dựa vào việc một set sai có thể được loại.

Đề thi: L=6000, W=1500 mm; gap=1 mm; epsilon=10^-6 theo đề. Rà lại checker chính thức khi có; R0.4 không tự định nghĩa dung sai cho phép vi phạm lớn hơn. Quản lý một cấu hình chính sách geometry được version hóa, rõ đơn vị mm và mm².

## 2. Dữ liệu chuẩn
Các record sau là schema logic, chưa phải API hoặc lựa chọn ngôn ngữ cuối:

```text
Problem { problem_digest, L, W, gap, tolerance_policy_id,
          ShapeType[] }
ShapeType { id, q, original: Polygon(vertices ordered) | Circle(radius),
            area_value, anchor, anchor_radius_bound, source_index }
Pose { shape_id, instance_uid, x, y, theta }
LayoutSnapshot { problem_digest, revision, poses[], counts,
                 validity_scope, source, parent_revision }
Target { k, missing_by_type[], bound_ref?, provenance }
WorkingState { layout, target, constraint_violations?, capabilities }
ValidatedBlob { exact_output_bytes, digest, problem_digest, checker_version,
                n, WA_for_ranking, certificate, validated_at }
Candidate { candidate_uid, shape_id, pose, scope_revision, source,
            proof_status, estimated_cost, geometry_policy_id }
Pattern { relative_poses[], inventory_vector, local_validity, provenance }
GraphView { snapshot_revision, candidate_pool_digest, gap_policy,
            edges[], unknown_pairs?, cover_certificate? }
CapacityReport { status, target, fixed_layout_digest, pool_digest,
                 deficit_vector, flow, demand, cut_witness?, scope }
```

Pose translation (x,y) định nghĩa vị trí anchor. Polygon anchor chọn cố định một điểm gốc (đề xuất đỉnh đầu tiên; có thể dùng centroid sau benchmarking nhưng phải version hóa); transform mỗi vertex v: R(theta)(v−anchor)+(x,y). Không đổi nguyên bản hoặc correspondence để làm thuận tiện cho engine. Circle anchor tâm; theta canonical bằng 0. Radius bound là cận trên của max distance từ anchor đến mọi điểm shape, dùng trong chứng minh Hausdorff. Ở internal engine có thể chọn frame khác nhưng adapter phải khai báo cách đổi về frame chuẩn. instance_uid duy nhất cho mỗi chi tiết vật lý, shape_id theo input. UID chỉ trong invocation, không gắn test identity.

Phân biệt geometry policy cho search và verifier. Coordinate f64 là mặc định thiết kế; near-threshold robust predicate / high precision fallback hoặc conservative rejection. Đừng dùng fixed epsilon gia tăng tùy tầng; các quyết định khác nhau (wall, gap, rigid, arithmetic) có policy rõ. Xuất tọa độ ít nhất 9 chữ số thập phân như đề khuyến nghị; verify sau serialize. Tạo safety slack δ riêng cho engine nếu cần, không sửa luật; đo loss do δ. f32 engine cần kiểm output reconstruct, dự phòng bị reject; repair nhẹ nếu còn ngân sách. Không gọi một output từ engine là valid vì engine self-check.

## 3. Các mức trạng thái
- UNSCREENED: mới được tạo, có thể sai.
- PROXY_PASS/PROXY_FAIL: dùng để sắp hạng hoặc lọc **chỉ khi chứng minh sai/đúng theo chiều bảo thủ tương ứng**; không phải chứng nhận.
- EXACT_LOCAL_PASS: kiểm với các shape/tường đã biết trong snapshot; không bảo đảm các proposal khác độc lập.
- WORKING_INFEASIBLE: biết overlap/vi phạm, chỉ optimizer sử dụng.
- FEASIBLE_PARTIAL: correct geometry theo kernel, có thể thiếu quota.
- FEASIBLE_KPLUS: candidate > target với đủ quota hoặc có dư. Giá trị geometry có thể vẫn cần verify chính thức.
- VERIFIED: chỉ khi final output bytes được independent verifier chứng nhận trong problem, checker version và geometry policy cụ thể; immutable.
- UNKNOWN / TIMEOUT / STALE / ERROR: không đồng nhất với infeasible.

Bản sao layout sửa một vị trí tăng revision; blocker/candidate graph phụ thuộc revision cũ bị stale trừ khi incremental update chứng minh đầy đủ (bao gồm cặp mới và thay đổi bbox). VerifiedBlob không dùng revision để vô hiệu hóa bytes cũ vì giữ snapshot riêng.

## 4. Invariants (bất biến)
I1. Input immutable; shape IDs duy nhất, counts q_i >0 theo đề, polygon/radius đúng schema. Engine không thay q_i hoặc area gốc.
I2. Mỗi pose rigid translation/rotation trong frame chuẩn; no mirror/scale. Kiểm serialized vertices không chỉ pose nội bộ. Đề mô tả best-fit rigid reconstruction dùng trung bình đỉnh và phép quay số phức, sau đó kiểm từng residual ≤ε; mọi kiểm wall/gap trên bản fit chính xác, không phải đỉnh thô. Verifier phải thực hiện semantics này (với robust handling near-degenerate) và đối chiếu checker thật. Edge-based reconstruction chỉ là fast precheck nếu bảo thủ và có fallback, không thay best-fit. Circle radius từ input không nhận radius khác.
I3. Mỗi shape hoàn toàn trong sheet (tường chạm allowed); không áp dụng g/2 cho tường như heuristic bắt buộc.
I4. Solid closed shapes không overlap; khoảng cách ≥g theo tolerance chính thức. Broad phase chỉ bỏ qua cặp chắc chắn không xung đột; circle/polygon, concavity, containment, crossing, collinear, near contact đều được kiểm. Distance biên bằng 0 khi giao; containment không được đánh nhầm là cách nhau dương.
I5. Final counts mỗi type = n q_i. Tính n=min_i floor(count_i/q_i) từ subset hình học valid; trim dư deterministic, không trim để giấu invalid set giữa các retained shape; recompute và verify. Trimming chỉ xóa shape, không thể tạo collision.
I6. Mỗi set_id có đúng q_i loại i; chọn ID theo quy tắc judge, stable sort theo canonical ID & pose/UID. Không trộn foreign piece_id, duplicate cùng instance.
I7. Chỉ emit byte buffer đã verified; xác nhận digest của bytes final, input digest và checker policy. Không round/serialize lại sau verify. Chứng nhận logic internal, không phải chữ ký hay official score.
I8. Nghiệm đã verify tốt nhất theo n không bị mất do working rollback, worker crash, stale result hoặc heuristic.
I9. Không suy ra global infeasible từ finite candidates, timeout, heuristic failure hoặc surrogate score.
I10. Không external network/test identity/table of layouts. Thư viện, local parameters và model weights có thể được đóng gói nếu permitted; provenance rõ.

## 5. Hợp đồng dịch vụ
| Dịch vụ | Input/Output | Lời hứa và giới hạn |
|---|---|---|
| Geometry.bounds | shape/pose -> outward AABB, radius bound | Conservative containment; rounding policy |
| Geometry.relation | poses -> conflicts/compatible/unknown + witness | exact-policy narrow phase; unknown xử lý fail closed |
| Geometry.inside | shape/pose -> yes/no/unknown | Không dùng raster như final |
| Candidate.generate | snapshot, k, spec, budget -> stream pool | Có thể không đầy đủ; ngừng bất kỳ lúc nào |
| Pattern.build | type list/inventory, budget -> motifs | Relative geometry checked, ngoài sheet tại placement thì reject |
| Blockers.query | candidate, snapshot -> blockers hoặc unknown | Chỉ scope hiện tại; exact kiểm lại |
| Conflict.query | pair candidate -> conflict/compatible/unknown | Không đồng nhất unknown với compatible |
| Capacity.check | fixed F, target k, exact filtered finite pool P -> CapacityReport | Infeasible certificate chỉ theo F/P hợp lệ; flow full chưa chứng minh feasible |
| Engine.search | immutable snapshot(s), target, services, budget, RNG -> events/proposals | Không mutate shared best; stop/timeout/error rõ |
| State.apply | proposal, expected_revision -> new working snapshot/STALE | Không publish nghiệm |
| Policy.choose | observation, action_mask -> action + allocation | Không bypass verifier/deadline |
| Verify | exact serialized output + canonical input -> token/failure | Độc lập engine, all-pairs hoặc sound filtering; fail closed |
| Incumbent.commit | ValidatedBlob -> accepted/retained | Check digest, monotonic verified n |
| Trace.record | event scope, times, cost, outcome | Dev replay, optional runtime logging cap |

Capability declaration của adapter: supports_polygon_concave, circle_exact_or_conservative_approx, wall_contact, exact_gap_policy, arbitrary_rotation/support_angle_domain, fixed_bin, kit_quantity, warm_start, deterministic_seed, stream_incumbent, cooperative_stop, internal_threads, memory_limit, source/license/version. Mỗi flag là VERIFIED / UNVERIFIED / UNSUPPORTED, không mặc định true. Có adapter chỉ có bundle-complete output, có thể import qua convert+verify nhưng không nhận partial snapshot.

## 6. Bounds và phép xấp xỉ
Cận area: n ≤ floor(LW/A_kit) với exact closed sheet và no-overlap; theo spec checker kiểm rigid fitted shapes trong sheet nới epsilon, dùng U=floor((L+2ε)(W+2ε)/A_kit) với rounding bảo thủ. Cần parity checker thực tế; gap g−ε>0 nên interiors tách nhau. Circle area và tổng area dùng interval/outward rounding khi dùng hard stop. Nếu chưa có cận có chứng nhận, chỉ dùng làm estimate.

Cận nở hình gap/2: với r=(g−ε)/2, Minkowski expansion của các shape chỉ chạm hoặc rời nhau nếu center-to-solid đúng theo quy định; vỏ mở rộng nằm trong sheet nở theo tolerance và r. Có thể dùng tổng area nở (Steiner/convex hoặc valid lower bound) và cận trên container. Không thay shape nonconvex bằng convex hull cho lower bound area nở nếu hull lớn hơn shape; dùng chính lower bound chứng minh đúng. Nếu tolerance reconstruction khác, cần derive lại. Tham chiếu proof R0.3 và định luật hình học tương ứng; chỉ hard bound ở chế độ CERTIFIED. Trên instance pilot cũ cận chỉ shrink một đơn vị ở 4/12 và chưa chạm nghiệm, không claim lợi ích search.

Angle/translation cell bound: nếu pose đổi Δt, Δθ (khoảng cách góc ngắn nhất), Hausdorff displacement ≤ ||Δt||+2r sin(|Δθ|/2). Khoảng cách solid giữa hai shape thay đổi không quá tổng displacement bounds. Có thể certify một cell là far-away hoặc conflict theo điều kiện strict và conservative arithmetic; đối với tường cần bound support extrema tương ứng. Cell không được prune global nếu discretization chỉ sample hoặc chưa cover toàn không gian.

Representation nhiều cấp: analytic circle, polygon exact policy, convex decomposition/GJK cho convex subproblem, AABB/sweep index, hull outer, raster/EDT/scanline, NFP. Proxy outer/inner phải chứng minh chiều bao; sampling không chứng min distance. NFP theo angle samples không đảm bảo full rotation domain. Cache key gồm shape version, angle đúng, gap, tolerance, kernel version; bucket chỉ dùng hint. Broad-phase overhead đo trên PC.
