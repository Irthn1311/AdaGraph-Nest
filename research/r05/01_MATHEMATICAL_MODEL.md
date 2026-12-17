# 01 — Mô hình bài toán và cận an toàn

## 1. Định nghĩa từ đề
Tấm R=[0,L]×[0,W], L=6000,W=1500 mm. Loại i=1..m có compact solid S_i (đa giác đơn CCW hoặc đĩa), q_i nguyên dương, A_i diện tích. Tổng q_i≤40, m≤30, polygon 3–256 đỉnh. Khe g=1 mm giữa mọi chi tiết, không giữa chi tiết và mép. Góc θ∈[0,2π), tịnh tiến bất kỳ, không phản chiếu, không scale. Đề kiểm rigid best-fit residual≤ε=10^-6 mm, rồi gap≥g−ε, contained trong Rε=[−ε,L+ε]×[−ε,W+ε]. Dùng geometry nội bộ strict/slack tùy engine, verifier theo checker policy; không lợi dụng tolerance để tăng packing bằng vi phạm.

Với mỗi pose p=(i,t,θ), A(p)=t+Rot(θ)(S_i−a_i), a_i anchor (đỉnh đầu, tâm circle). Mỗi instance physical có uid. Circle θ=0. Cho k cố định:
```
F(k): tìm p_ij,  j=1..k*q_i
      A(p_ij) subset R  (ideal; checker uses Rε)
      dist(A(p_ij), A(p_uv)) >= g  for all distinct copies
maximize k ∈ Z_{>=0}
```
dist là inf Euclidean distance giữa **solid**, bằng 0 nếu giao/chạm/containment. Không chỉ distance biên. Bài toán nonlinear/nonconvex, continuous; hai bản đối xứng là loại riêng; arbitrary angles không đồng nghĩa phải sample mọi góc.

A_kit=Σ_i q_i A_i. WA(k)=LW−k*A_kit. Mỗi instance cố định A_kit>0 nên max k tương đương min WA. Official aggregate WA cộng qua test, hai tổng chênh dưới 0.01 mm² tie-break elapsed. Không thay bằng tổng số kit qua instance khác area, packing density proxy, hay thời gian tìm ra best. Invalid/timeout có thể mất cả test theo mô tả scoring; verify fail closed. Empty output {"placements":[]} hợp lệ schema, không đảm bảo điểm tốt.

## 2. Group quota và monotonicity
Với any valid F, counts c_i = số physical instances type i. K(F)=min_i floor(c_i/q_i). Trim giữ deterministic K(F)q_i của từng loại, xóa dư không sinh collision. Output set_id=1+floor(index_i/q_i) với index_i=0..Kq_i−1 trong thứ tự ổn định từng loại. Mỗi set có đủ q_i và không có ràng buộc vị trí cụm.

F(k) feasible => F(j) feasible mọi 0≤j≤k do xóa bộ. **Đảo lại không đúng khi heuristic không tìm ra k**. Chỉ binary search/prune target nếu có certificate global infeasible; heuristic failure làm update score/policy, không xóa target k lớn hơn. Nếu solver feasibility chỉ tìm ra partial counts, lưu working state; không coi status success toàn target cho tới verify quota. Full set count khác raw occupancy.

Nếu muốn dùng knapsack:
- Exact formulation chọn x_p ở finite pool, maximize z integer với Σ_{p:i}x_p≥q_i*z và conflict constraints. Hoặc enforce equality Σ=q_i z (xóa dư không thiệt objective). Không mặc định native solver có grouped constraint.
- Native knapsack profit per-piece dù =A_i hay q-derived weight **không** tương đương group objective (ví dụ q=(1,1), 10 A và 0 B có profit cao nhưng 0 bộ). Dùng target copies hoặc trim/repair như heuristic, không claim objective exact.
- Mô hình direct F(k) dùng exactly kq_i copies, bin duy nhất, free rotation, mirror false; exact feasibility objective semantics không có nghĩa library search complete.

## 3. Cận trên U có scope
Cận area lý tưởng U0=floor(LW/A_kit). Theo tolerance checker, dùng A_Rε=(L+2ε)(W+2ε). Bởi fitted shapes rigid và gap g−ε>0, interiors rời nhau:
    k <= floor(A_Rε / A_kit).
Diện tích polygon từ shoelace theo coordinates decimal gốc; có thể rational integer scaled 10^6, circle πr² dùng interval π; nếu không đủ numeric rigor, upper bound numerator và lower bound denominator, outward rounding cho ratio rồi floor. Với output đã certified n, nếu U<n thì bound invalid/bug, disable và log. Chỉ dừng khi n=U và U sound đúng checker. Tolerance thật/official checker chưa chạy nên cận design proof, cần parity.

Cận nở nửa khe: chọn 0<r<(g−ε)/2, outward-safe (ví dụ gần nửa khe với biên bảo thủ). B_i=S_i⊕D_r. Với layouts hợp lệ, các B_i disjoint vì 2r<g−ε và union nằm trong Rε⊕D_r. A(Rε⊕D_r)=(L+2ε)(W+2ε)+2r[(L+2ε)+(W+2ε)]+πr². Nếu tìm được lower bound l_i≤area(B_i), thì
    U_gap=floor(UpperArea(Rε⊕D_r) / Σq_i*l_i).
- Circle exact expansion π(radius+r)^2.
- Convex polygon expansion A_i+r*perimeter_i+πr², certified convexity and lower-rounded A,P.
- Concave polygon: không áp convex formula/convex hull như lower bound; chọn max(A_i, lower bound từ inscribed geometry đã chứng minh, hoặc valid offset union area lower bound). Có thể dùng Brunn–Minkowski expansion ≥ (sqrt(A_i)+sqrt(πr²))² nếu đo solid measurable và arithmetic bảo thủ; R0.5 bổ sung nhánh tùy chọn, định lý và scope xem 09 D06 (không benchmark). Cận r=0 luôn có fallback.
- Cận per-type: nếu chứng minh không orientation nào lọt Rε, q_i>0 => k=0. AABB ở chỉ một angle không đủ. Circle diameter > min side theo tolerance là explicit obstruction.
U_cert=min among certified bounds, else U_est only used for target ranking. Bound không đưa thông tin hình dạng không gian đủ cho optimum thường; dữ liệu prior only shrink một đơn vị ở vài instance.

## 4. Working objective cho target k
d_i=max(0,kq_i−c_i), D=Σd_i. Số complete kits b=K(F) nếu F geometry valid, không tính b cho overlap as certified. Define violation V(F)=Σ_wall v_wall + Σ_pairs w_pq*v_pair, nonnegative proxies normalized (vd penetration depth/clearance deficit); pair overlap distance=0 nên gradient flat nếu chỉ distance, cần overlap/separating loss khác ở engine (04). Safe predicate vẫn độc lập.
Lexicographic/weighted heuristics dùng (D, V, compactness, estimated future capacity, time). Cho phép temporary decrease b/increase V trong working state. Validated incumbent score n chỉ monotonic. Store topologies khác nhau vì cùng b có thể dễ/khó add.
Quản lý candidate k:
- Lower bound best certified n*. Always consider n*+1 if not certified impossible; optional jump k based on area/density/known bounds and previous success.
- Observed k failure only marks (source,target,seed,budget,cause), allows growing budget/change engine/restart, including k'>k if new evidence.
- If global bound tight terminate; if no budget terminate with verified best.
