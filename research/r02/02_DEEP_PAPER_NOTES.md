# R0.2 — Deep paper notes (đọc có trọng tâm)

## Quy ước
Primary full text sections = truy cập được văn bản phương pháp chọn lọc, không hứa đã đọc mọi dòng. Indexed sections = truy xuất tóm lược chỉ mục theo đoạn paper; không thay cho PDF original; số liệu sau cần đối chiếu bảng gốc trước trích học thuật. Abstract = mức tổng quan. Technical documentation = tài liệu solver online đang thay đổi, không chứng minh bản cài/hardware đã chạy.

## 1. Sparrow (Gardeyn et al., arXiv:2509.13329v4), global backbone
Nguồn: [v4, 06/10/2026](https://arxiv.org/html/2509.13329v4), đọc các mục 2–4, 6–9, 11 (các đoạn chọn), không trực tiếp kiểm code v4 trong vòng này.
Objective của tác giả: tất cả items, width cố định, minimize strip length. Relax collision trong working state, giảm chiều dài strip rồi tìm nghiệm khả thi. Khi thất bại, incumbent feasible không mất; lưu working proposals và làm perturbation. Họ dùng engine Jagua truy danh sách collision, không chỉ binary test.

### Ba thiết kế đáng học
(a) Collision severity = proxy overlap dựa trên poles (các hình tròn nội tiếp), sau đó thêm decay để trường hợp cạnh giao dù poles chưa giao vẫn có hướng tối ưu. §6.3 dùng shape penalty: đặt lambda_i=sqrt(area convex hull(S_i)), lambda_ij=sqrt(lambda_i*lambda_j), nhân với căn của overlap proxy. Đây là đánh giá mức khó phá collision giữa hình lớn/lõm, không phải khoảng cách chính xác hay validator.
(b) Guided Local Search: mỗi cặp collision có trọng số điều chỉnh động; persistent issues được nhấn mạnh, cặp không va chạm giảm dần về 1. Sample pose global + near incumbent + refine, đánh giá có trọng số. §7–8 chỉ lựa chọn candidate rời rạc khi search, nhưng không ấn định một finite angular grid cố định như ràng buộc bài toán.
(c) Separation có backtracking/stagnation, exploration rộng, compression hẹp. Nhiều worker thử neighborhood, chọn best. Thời gian dài trong benchmark strip không tự chuyển sang 120s complete sets. Code/primitives version phải pin đúng trước so sánh.

### Transfer
A. Target k*q_i fixed rectangle: dùng separation trực tiếp hoặc adapter strip. Không cần minimize chiều dài nếu đã fit 6000.
B. Search penalty hỗ trợ vượt local minima ở dense layouts, không nhập chung với valid quality.
C. Set-aware wrapper, warm start gần k+1, dự đoán lợi ích theo budget. Phải có đối chứng equal-time extra Sparrow, fixed target with restart và PackingSolver.
D. Collision pairs/weight có thể nhìn như dynamic graph; "dùng graph" không mới.
Chưa biết API/code hiện hành expose partial warm start nào; verify source at pinned commit, không hứa port dễ.

## 2. Jagua (Gardeyn et al., IJOC; arXiv:2508.08341), geometry/search separation
Nguồn: [author-accepted manuscript](https://arxiv.org/pdf/2508.08341), §3, §5–8 chọn lọc; DOI 10.1287/ijoc.2024.1025.
Họ dùng hazard abstraction (hình đang đặt sinh vùng cấm bên trong, container sinh vùng cấm bên ngoài). Quadtree phân vùng no/partial/full: một vùng đầy hazard có thể kết luận collision, vùng sạch bỏ qua; phần không quyết được phải narrow phase. Khi move/insert/remove, cập nhật cây. Fail-fast dùng shapes nằm bên trong polygon (poles và piers), collision của subset nghĩa là collision của original, nhưng absence không chứng minh safe. Sau đó kiểm polygon gốc. Simplification thay thế hazard phải bảo thủ, vì bỏ phần nguy hiểm có thể tạo false feasible. Độ chính xác của kernel là khác với độ tốt objective.
Transfer: cached shape geometry per type, dynamic geometry index per actual copy, tri-state query: SAFE / COLLISION / UNKNOWN. Sử dụng original full checks cho unknown; don't use circles/poles as all-shape replacement. Cần benchmark cost của update, query, original verify và dense case. Native circles exact trong validator; nếu backend approximate, outer polygon cho search bảo thủ, test near border and gap. Không đồng nhất f32 backend với checker double.

## 3. GeoNest (Du et al., arXiv:2609.38863, 30/09/2026), đối thủ gần nhất về repair
Nguồn: [arXiv abstract](https://arxiv.org/abs/2609.38863), truy xuất indexed method snippets 87–107, 109–149, 151–157, 159–169 và ablation 239–265, conclusion 306–308. Direct PDF/HTML lỗi truy cập, số liệu indexed cần đối chiếu full paper. Preprint, không xem như peer-reviewed.
Setting: fixed circular container, irregular knapsack, maximize selected item area/profit; không thấy complete-set constraint trong đoạn đã xem. Their pipeline:
1. Feasible incumbent, unpacked frontier, residual pockets và archive, remaining budget. Pockets phát sinh bằng cửa sổ đa tỉ lệ radial/angular, area/bbox chỉ là compatibility filter.
2. Với một target–pocket pair, sample poses mô tả vì sao target không thể đặt; xem incumbent blockers và overlap, chọn explanatory pose.
3. Từ blocker core mở rộng các release modes local/connected/deeper; có admitted unpacked items — không phải chỉ sửa duy nhất một target. Mỗi repair action kèm cap theo complexity; cân bằng slots, loại action trùng, kiểm retry, đa dạng mode.
4. Hetero graph gồm target, pocket, blocker, action và context/archive nodes. Typed relation GNN actor/critic dự đoán điểm action; mask invalid, trộn geometric prior, train PPO, infer argmax.
5. Backend fixed-item repair: giữ nguyên phần không release; released/admitted movable/optional. Có thể đổi subset để tăng utilization. Checker độc lập disk; plateau allowed ở search context, certified best monotonic.
### Reported evidence (chưa xác minh bảng gốc)
Abstract mô tả 2391 instances và average utilization gain khoảng 0.9% trên ba nhóm chính, 0.6% trên industrial held-out (không nhất thiết là relative percent; indexed sections mô tả percentage points). Indexed ablation 350s initial + 300s takeover: Generic-LNS +0.37 pp; failure-aware random +0.66, score +0.73, MLP +0.77, GNN +0.87. Chú ý chi phí 650s khác 120s, setting khác; trên các snippets gain từ grounding lớn hơn gain của policy. Không dùng số này làm dự đoán điểm thi.
### Transfer và giới hạn claim
- Failure-aware neighborhood/compiler đã có; relation-based policy đã có; admitted multiple items/fixed-item solver đã có; budget cap/archives đã có. Không tuyên bố các cơ chế ấy là mới.
- Đề xuất H1b phải chứng minh marginal utility của **joint target demand constraints + candidate pose incompatibility + union blocker** so với failure-grounded single/existing generic LNS. Chưa xác minh GeoNest có/không exact joint pose formulation; đánh dấu unknown, đọc PDF trước novelty claim.
- Sự khác biệt xác định được: objective n complete sets với q_i, rectangular sheet, khi reinsertion cần đủ đúng multiplicities thay vì optional profit. Một adaptation chưa đủ novelty học thuật.
- Học controller sau khi đã chứng minh failure compiler tốt. Đối chứng score/random/MLP nếu train, không so chỉ với random global.

## 4. Smart Nesting (Abdou et al., 2024), grouping compatibility
Nguồn primary [§Problem formulation, Methodology, Experiments, Limitations](https://doi.org/10.1007/s10845-023-02179-0).
Bài toán nhắm clustering trước khi xếp lên nhiều tấm material. GRG là graph cạnh weighted compatibility GCI; actor inductive dự đoán compatibility từ raster geometry features; critic transductive học edge weights từ reward của các subgraphs. Dùng autoencoder trên hình học raster, GCNConv, clustering đổi sang CVRP; cuối cùng backend placement giải mỗi group. GCI không có nhãn trực tiếp và phụ thuộc grouping. Objective groups tương thích không bảo đảm một placement cụ thể.
Private 2500 CAD parts, sheets 3000×3000; tác giả công bố gain về runtime/scrap so DeepNestPort. Điểm hạn chế paper tự ghi: dùng dummy environment mô phỏng reward trong training, không phải realistic nesting engine; metaheuristic CVRP có thể kém hoặc timeout. Vì vậy không suy kết quả multi-sheet grouping sang fixed sheet complete kits.
Transfer: static type compatibility prior dùng để sinh motif/coarse ranking, tránh encode mọi copy redundant; actual pose graph khác static compatibility graph. Nếu học, ưu tiên dữ liệu trace layout thật, compare handcrafted score và inference cost. Không buộc nhóm trước rồi không được tháo.

## 5. Nest smarter, not harder (Abdou et al., online 2025), học chọn góc
Nguồn: [paper primary §Problem, RL, data, experiments, limitations](https://doi.org/10.1007/s10845-025-02620-6).
Hybrid policy: rule chọn thứ tự, RL chọn rotation dựa vào geometry semantics, geometry placement tìm xy hợp lệ bằng NFP. Reward gồm compactness, adherence, utilization; PPO train. Test TRU và open datasets; bài so DeepNestPort ở discretization 45° trên thí nghiệm TRU. Reward ablations có các phương án incomplete nesting; tác giả ghi chi phí hình học CPU làm huấn luyện chậm. Đây không phải công trình chứng minh learned continuous search vượt tất cả solver. 
Transfer: chọn góc là candidate generation module độc lập, không thay checker. Dùng edge direction/symmetry và cheap prior trước; compare uniform sampling same query count, optimize actual valid n. Không đào tạo policy nặng chỉ vì angle free.

## 6. PoT (Lehuger & Henon-Just, arXiv:2606.10611), learning-to-improve
Nguồn: [paper index](https://arxiv.org/abs/2606.10611), indexed extended abstract, snippets 111–119, 159–171, 195–199, appendix; [rl_nester](https://github.com/alehuger/rl_nester). Direct arXiv full text error; dùng indexed summaries + repo description, không coi đọc full PDF.
Objective unconstrained packing of fixed items minimizing enclosing rectangle (PCB-like). Contour patchification, cyclic positional and polygon-ID embeddings, cross-polygon attention; per polygon vector. Stage1 chọn polygon + relative rotation bin (720); Stage2 sinh NFP feasible-boundary samples conditioned on chosen item/angle rồi chọn translation. Learning to Improve/PPO; max-reward gắn best occupancy. Predicted action không thể tự chứng nhận geometry; NFP supplies feasible candidates under discretization.
Reported benchmark small P4/P8, 15 instances per tier, 3 seeds theo indexed sections. P4 near parity (mean gap +0.01 pp), P8 -3.76 pp vs adapted Sparrow theo indexed extended abstract. Main text vs appendix có thể khác số training steps; không chốt con số trước đọc PDF. Index nêu nhiều GPU/huấn luyện dài, không phù hợp giả định laptop/hackathon. Không so direct improvement với our contest.
Transfer: two-stage decision architecture giảm cost: chọn item/type/angle rồi mới compute expensive candidate poses. Làm cheap scoring first; không biến dense hundreds-copy attention thành core. Chỉ cân nhắc learning khi trace và generalization rõ.

## 7. Periodic nesting và cutting-stock demand
Costa et al. (2009) [DOI](https://doi.org/10.1016/j.ejor.2007.09.012), abstract/intro; single-shape congruent repeats. Nielsen (2007) [trích trong thesis, pages 66–68](https://di.ku.dk/forskning/Publikationer/tekniske-rapporter/tekniske-rapporter-2008/08-06.pdf#page=66): lặp multi-shape layout không cần straight seam giữa các chu kỳ; so strip vs periodicity, garment instances. Abstract/page excerpt, full chapter chưa đọc. Không gán novelty cho periodic multi-shape chỉ vì Costa dùng một shape.
Song & Bennell [column generation and sequential heuristic procedure](https://eprints.soton.ac.uk/352258/1/Song%2526Bennell_JORS_final.pdf#page=1), abstract: cutting stock fixed-length multiple sheets, repeated patterns satisfy demand; pricing heuristic beam search, tradeoff pattern count/material. Del Valle et al. [knapsack & cutting stock irregular shapes](https://www.ic.unicamp.br/~fkm/publication/irregular.pdf#page=1), abstract: NFP, GRASP, grouping rectangular blocks và column generation. Related but not our single-sheet objective. 
Transfer: a motif count vector is a column representing candidate geometry; combinational selection can prioritize demand. Cannot treat sum of estimated areas of overlapping blocks as true sheet fit or use heuristic pricing to certify bound. Motifs optional.

## 8. Shadoks — CG:SHOP 2024
Nguồn primary 9-page [technical paper](https://pageperso.lis-lab.fr/guilherme.fonseca/CGSHOP24conf.pdf), §§2–3 chọn lọc; [expanded version](https://cgt-journal.org/index.php/cgt/article/view/80), §2.4 search excerpt.
Fixed convex polygon container, item values, translations only. Initial solves IP on sampled placements/conflicts, or utility-sorted greedy with grid/random local poses then push. Slates (ứng viên nhóm nhiều items fixed relative poses) generated using pair graphs; reuse and decrement counts. Fill/dig local search makes free pockets and can replace conflicting items if value gain. Precompute clusters sometimes worsens; time control is explicit concern.
Transfer: graph-generated motifs and replacement not novel; area-based profit may favor wrong types in complete-set objective. Useful comparator **fill/dig + quota-consistent scoring** and finite candidate conflict model; discrete translations in CG:SHOP not direct substitute continuous rotation. We do not copy code or claims.
